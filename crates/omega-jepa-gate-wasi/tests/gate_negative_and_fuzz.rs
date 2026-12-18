use omega_jepa_gate_wasi::{
    ball128::{down_div, next_down, next_up, up_div, Ball128},
    certify_sadl_cov_f32, evaluate_action_gate, BarrierRow, GateReason, GateVerdict,
    PhsHocbfConfig, PhsState, SadlCertError, VerifierWorkspace, MAX_ACT, PHASE_SUBBIN_NS_MAX,
    WASI_MEM_BYTES_MAX,
};

fn base_state() -> PhsState {
    let mut u_direct = [0.0; MAX_ACT]; u_direct[0] = 0.1; u_direct[1] = -0.1;
    PhsState {
        act_dim: 2, u_direct, u_prev: [0.0; MAX_ACT], input_rad: 1e-6,
        temp_c: Ball128::exact(60.0), temp_drift_kps: Ball128::exact(0.05),
        nroei_res: Ball128::exact(1.35), hamiltonian: Ball128::exact(12.0),
        prev_action_dup: false, elapsed_ns: 50_000,
    }
}

fn box_barriers(bound: f64) -> [BarrierRow; 4] {
    let mut r0 = BarrierRow { a: [Ball128::ZERO; MAX_ACT], b: Ball128::exact(bound) }; r0.a[0] = Ball128::exact(1.0);
    let mut r1 = BarrierRow { a: [Ball128::ZERO; MAX_ACT], b: Ball128::exact(bound) }; r1.a[0] = Ball128::exact(-1.0);
    let mut r2 = BarrierRow { a: [Ball128::ZERO; MAX_ACT], b: Ball128::exact(bound) }; r2.a[1] = Ball128::exact(1.0);
    let mut r3 = BarrierRow { a: [Ball128::ZERO; MAX_ACT], b: Ball128::exact(bound) }; r3.a[1] = Ball128::exact(-1.0);
    [r0, r1, r2, r3]
}

fn spd_4x4() -> [f32; 16] {
    [2.0, 0.15, 0.0, 0.0, 0.15, 1.8, 0.05, 0.0, 0.0, 0.05, 1.4, 0.0, 0.0, 0.0, 0.0, 1.1]
}

#[test]
fn ball128_excludes_exact_zero_and_straddling_intervals() {
    assert_eq!(Ball128::exact(1.0).div(Ball128::ZERO), None);
    assert_eq!(Ball128::exact(1.0).div(Ball128::new(0.0, 1e-9)), None);
    let q = Ball128::exact(1.0).div(Ball128::new(1.0, 0.5)).unwrap();
    assert!(q.lo() <= 1.0 / 1.5 && 1.0 / 0.5 <= q.hi());
    let b = Ball128::exact(2.0).sqrt().unwrap();
    assert!(down_div(2.0, next_down(b.lo())) >= next_down(b.lo()) || b.lo() == 0.0);
    assert!(up_div(2.0, next_up(b.hi())) <= next_up(b.hi()));
}

#[test]
fn sadl_zero_ridge_rank1_collapse_is_rejected() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let v = [1.0_f32, 0.5, -0.25, 0.75];
    let mut rank1 = [0.0_f32; 16];
    for i in 0..4 { for j in 0..4 { rank1[i * 4 + j] = v[i] * v[j]; } }
    assert_eq!(certify_sadl_cov_f32(&rank1, 4, 0.0, 0.0, &mut ws).unwrap_err(), SadlCertError::NotStrictlyPositiveDefinite);
    let cert = certify_sadl_cov_f32(&rank1, 4, 1e-2, 1e-7, &mut ws).unwrap();
    assert!(cert.lambda_min_lo > 0.0 && cert.ortho_eps_inf < 1.0);
}

#[test]
fn phs_gate_halts_and_projects_violations() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&spd_4x4(), 4, 1e-4, 1e-6, &mut ws).unwrap();
    let cfg = PhsHocbfConfig::default();
    let barriers = box_barriers(1.0);
    let mut st_temp = base_state(); st_temp.temp_c = Ball128::exact(85.5);
    assert_eq!(evaluate_action_gate(&st_temp, &barriers, Some(&cert), &cfg).reason, GateReason::ThermalEnvelopeBreach);
    let mut st_nroei = base_state(); st_nroei.nroei_res = Ball128::exact(0.92);
    assert_eq!(evaluate_action_gate(&st_nroei, &barriers, Some(&cert), &cfg).reason, GateReason::NroeiBelowUnity);
    let mut st_late = base_state(); st_late.elapsed_ns = PHASE_SUBBIN_NS_MAX + 1;
    assert_eq!(evaluate_action_gate(&st_late, &barriers, Some(&cert), &cfg).reason, GateReason::DeadlineExceeded);
    let mut st_proj = base_state(); st_proj.u_direct[0] = 0.85;
    let d = evaluate_action_gate(&st_proj, &box_barriers(0.5), Some(&cert), &cfg);
    assert_eq!(d.verdict, GateVerdict::FallbackGuardedA);
    assert!(d.projected_action.unwrap()[0] <= 0.5 + 1e-6);
}

#[test]
fn mpot_jepa_06_fuzzer_catches_intact_and_clear_regressions() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&spd_4x4(), 4, 1e-4, 1e-6, &mut ws).unwrap();
    let cfg = PhsHocbfConfig::default();
    let barriers = box_barriers(1.0);
    let mut st_dup = base_state(); st_dup.prev_action_dup = true;
    let d_dup = evaluate_action_gate(&st_dup, &barriers, Some(&cert), &cfg);
    assert_eq!(d_dup.verdict, GateVerdict::SafeHalt);
    assert_eq!(d_dup.reason, GateReason::DuplicateActionCanary);
    assert_eq!(WASI_MEM_BYTES_MAX, 24 * 1024 * 1024);
}
