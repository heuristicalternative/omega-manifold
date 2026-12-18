use crate::ball128::Ball128;
use crate::sadl_whitening::SadlWhiteningCert;
use crate::PHASE_SUBBIN_NS_MAX;

pub const MAX_ACT: usize = 16;
pub const MAX_BARRIERS: usize = 16;

#[derive(Clone, Copy, Debug)]
pub struct PhsHocbfConfig {
    pub temp_max_c: f64, pub temp_drift_max_kps: f64, pub nroei_res_min: f64,
    pub hamiltonian_max: f64, pub action_abs_max: f64, pub slew_abs_max: f64,
    pub kappa2_soft_max: f64, pub kappa2_hard_max: f64, pub deadline_ns: u64,
}

impl Default for PhsHocbfConfig {
    fn default() -> Self {
        Self {
            temp_max_c: 85.0, temp_drift_max_kps: 0.35, nroei_res_min: 1.0,
            hamiltonian_max: 100.0, action_abs_max: 1.0, slew_abs_max: 0.5,
            kappa2_soft_max: 1.0e4, kappa2_hard_max: 1.0e6, deadline_ns: PHASE_SUBBIN_NS_MAX,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct BarrierRow { pub a: [Ball128; MAX_ACT], pub b: Ball128 }

#[derive(Clone, Copy, Debug)]
pub struct PhsState {
    pub act_dim: usize, pub u_direct: [f64; MAX_ACT], pub u_prev: [f64; MAX_ACT],
    pub input_rad: f64, pub temp_c: Ball128, pub temp_drift_kps: Ball128,
    pub nroei_res: Ball128, pub hamiltonian: Ball128, pub prev_action_dup: bool, pub elapsed_ns: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GateVerdict { AcceptDirect, FallbackGuardedA, SafeHalt }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GateReason {
    AllBarriersPass, DeadlineExceeded, DuplicateActionCanary, NonFiniteState, InvalidActDim,
    ThermalEnvelopeBreach, NroeiBelowUnity, HamiltonianBreach, SadlMissingOrHardFail,
    SadlSoftMargin, ActionNormOrSlewExceeded, HocbfConstraintViolated,
}

#[derive(Clone, Copy, Debug)]
pub struct GateDecision {
    pub verdict: GateVerdict, pub reason: GateReason, pub min_margin_lb: f64,
    pub violated_row: Option<usize>, pub projected_action: Option<[f64; MAX_ACT]>,
}

#[inline]
fn eval_row_lb(row: &BarrierRow, u: &[f64; MAX_ACT], act_dim: usize, input_rad: f64) -> f64 {
    let mut acc = row.b;
    for i in 0..act_dim { acc = acc.add(row.a[i].mul(Ball128::new(u[i], input_rad))); }
    if acc.is_finite() { acc.lo() } else { f64::NEG_INFINITY }
}

fn check_norm_and_slew(u: &[f64; MAX_ACT], u_prev: &[f64; MAX_ACT], act_dim: usize, cfg: &PhsHocbfConfig) -> bool {
    for i in 0..act_dim {
        if !u[i].is_finite() || !u_prev[i].is_finite() { return false; }
        let ui = Ball128::exact(u[i]);
        let du = ui.sub(Ball128::exact(u_prev[i]));
        if ui.abs_hi() > cfg.action_abs_max || du.abs_hi() > cfg.slew_abs_max { return false; }
    }
    true
}

pub fn evaluate_action_gate(
    state: &PhsState, barriers: &[BarrierRow], sadl_cert: Option<&SadlWhiteningCert>, cfg: &PhsHocbfConfig,
) -> GateDecision {
    let halt = |reason: GateReason, lb: f64, row: Option<usize>| GateDecision {
        verdict: GateVerdict::SafeHalt, reason, min_margin_lb: lb, violated_row: row, projected_action: None,
    };
    if state.elapsed_ns > cfg.deadline_ns { return halt(GateReason::DeadlineExceeded, f64::NEG_INFINITY, None); }
    if state.prev_action_dup { return halt(GateReason::DuplicateActionCanary, f64::NEG_INFINITY, None); }
    if state.act_dim == 0 || state.act_dim > MAX_ACT || barriers.len() > MAX_BARRIERS {
        return halt(GateReason::InvalidActDim, f64::NEG_INFINITY, None);
    }
    if !state.input_rad.is_finite() || state.input_rad < 0.0 || !state.temp_c.is_finite()
        || !state.temp_drift_kps.is_finite() || !state.nroei_res.is_finite() || !state.hamiltonian.is_finite()
    { return halt(GateReason::NonFiniteState, f64::NEG_INFINITY, None); }

    let h_temp = Ball128::exact(cfg.temp_max_c).sub(state.temp_c).lo();
    let h_drift = Ball128::exact(cfg.temp_drift_max_kps).sub(state.temp_drift_kps).lo();
    if h_temp < 0.0 || h_drift < 0.0 {
        return halt(GateReason::ThermalEnvelopeBreach, h_temp.min(h_drift), None);
    }
    let h_nroei = state.nroei_res.sub(Ball128::exact(cfg.nroei_res_min)).lo();
    if h_nroei < 0.0 { return halt(GateReason::NroeiBelowUnity, h_nroei, None); }
    let h_ham = Ball128::exact(cfg.hamiltonian_max).sub(state.hamiltonian).lo();
    if h_ham < 0.0 { return halt(GateReason::HamiltonianBreach, h_ham, None); }

    let mut soft_sadl_warn = false;
    match sadl_cert {
        None => return halt(GateReason::SadlMissingOrHardFail, f64::NEG_INFINITY, None),
        Some(c) => {
            if c.lambda_min_lo <= 0.0 || c.ortho_eps_inf >= 1.0 || !c.kappa2_hi.is_finite() || c.kappa2_hi > cfg.kappa2_hard_max {
                return halt(GateReason::SadlMissingOrHardFail, -c.kappa2_hi, None);
            }
            if c.kappa2_hi > cfg.kappa2_soft_max { soft_sadl_warn = true; }
        }
    }

    let norm_ok = check_norm_and_slew(&state.u_direct, &state.u_prev, state.act_dim, cfg);
    let mut min_lb = h_temp.min(h_drift).min(h_nroei).min(h_ham);
    let mut worst_row: Option<usize> = None;
    for (idx, row) in barriers.iter().enumerate() {
        let lb = eval_row_lb(row, &state.u_direct, state.act_dim, state.input_rad);
        if lb < min_lb { min_lb = lb; }
        if lb < 0.0 && worst_row.is_none() { worst_row = Some(idx); }
    }
    if worst_row.is_none() && norm_ok && !soft_sadl_warn {
        return GateDecision {
            verdict: GateVerdict::AcceptDirect, reason: GateReason::AllBarriersPass,
            min_margin_lb: min_lb, violated_row: None, projected_action: None,
        };
    }

    let mut projected: Option<[f64; MAX_ACT]> = None;
    if let Some(vidx) = worst_row {
        let row = &barriers[vidx];
        let mut a_norm2 = 0.0_f64;
        let mut a_dot_u = row.b.mid;
        for i in 0..state.act_dim {
            a_norm2 += row.a[i].mid * row.a[i].mid;
            a_dot_u += row.a[i].mid * state.u_direct[i];
        }
        if a_norm2 > 1e-18 && a_norm2.is_finite() {
            let deficit = -eval_row_lb(row, &state.u_direct, state.act_dim, state.input_rad);
            let alpha = deficit.max(-a_dot_u) / a_norm2;
            let mut u_cand = state.u_direct;
            for i in 0..state.act_dim { u_cand[i] += alpha * row.a[i].mid; }
            let cand_norm_ok = check_norm_and_slew(&u_cand, &state.u_prev, state.act_dim, cfg);
            let all_rows_ok = barriers.iter().all(|r| eval_row_lb(r, &u_cand, state.act_dim, state.input_rad) >= 0.0);
            if cand_norm_ok && all_rows_ok { projected = Some(u_cand); }
        }
    }
    let reason = if worst_row.is_some() { GateReason::HocbfConstraintViolated }
        else if !norm_ok { GateReason::ActionNormOrSlewExceeded }
        else { GateReason::SadlSoftMargin };
    GateDecision { verdict: GateVerdict::FallbackGuardedA, reason, min_margin_lb: min_lb, violated_row: worst_row, projected_action: projected }
}
