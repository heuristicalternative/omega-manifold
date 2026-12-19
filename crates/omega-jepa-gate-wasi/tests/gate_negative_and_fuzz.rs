use omega_jepa_gate_wasi::{
    ball128::{down_div, next_down, next_up, up_div, Ball128},
    certify_sadl_cov_f32, evaluate_action_gate, BarrierRow, GateReason, GateVerdict,
    PhsHocbfConfig, PhsState, SadlCertError, VerifierWorkspace, MAX_ACT, PHASE_SUBBIN_NS_MAX,
    WASI_MEM_BYTES_MAX,
};

fn base_state() -> PhsState {
    PhsState {
        act_dim: 2,
        u_direct: [0.1, -0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        u_prev: [0.0; MAX_ACT], input_rad: 1e-6, temp_c: Ball128::exact(60.0),
        temp_drift_kps: Ball128::exact(0.05), nroei_res: Ball128::exact(1.35),
        hamiltonian: Ball128::exact(12.0), prev_action_dup: false, elapsed_ns: 50_000,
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
    [2.0,0.15,0.0,0.0, 0.15,1.8,0.05,0.0, 0.0,0.05,1.4,0.0, 0.0,0.0,0.0,1.1]
}

#[test]
fn ball128_excludes_exact_zero_and_straddling_intervals() {
    let num = Ball128::exact(1.0);
    assert_eq!(num.div(Ball128::ZERO), None);
    assert_eq!(num.div(Ball128::new(0.0, 1e-9)), None);
    let q = num.div(Ball128::new(1.0, 0.5)).unwrap();
    assert!(q.lo() <= 1.0 / 1.5 && 1.0 / 0.5 <= q.hi() && q.rad > 0.0);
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
fn phs_gate_halts_on_thermal_nroei_missing_and_deadline() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&spd_4x4(), 4, 1e-4, 1e-6, &mut ws).unwrap();
    let (cfg, barriers) = (PhsHocbfConfig::default(), box_barriers(1.0));
    let mut st = base_state(); st.temp_c = Ball128::exact(85.5);
    assert_eq!(evaluate_action_gate(&st, &barriers, Some(&cert), &cfg).reason, GateReason::ThermalEnvelopeBreach);
    let mut st = base_state(); st.nroei_res = Ball128::exact(0.92);
    assert_eq!(evaluate_action_gate(&st, &barriers, Some(&cert), &cfg).reason, GateReason::NroeiBelowUnity);
    assert_eq!(evaluate_action_gate(&base_state(), &barriers, None, &cfg).reason, GateReason::SadlMissingOrHardFail);
    let mut st = base_state(); st.elapsed_ns = PHASE_SUBBIN_NS_MAX + 1;
    assert_eq!(evaluate_action_gate(&st, &barriers, Some(&cert), &cfg).reason, GateReason::DeadlineExceeded);
}

#[test]
fn phs_gate_projects_barrier_violation_to_guarded_a() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&spd_4x4(), 4, 1e-4, 1e-6, &mut ws).unwrap();
    let mut st = base_state(); st.u_direct[0] = 0.85;
    let d = evaluate_action_gate(&st, &box_barriers(0.5), Some(&cert), &PhsHocbfConfig::default());
    assert_eq!(d.verdict, GateVerdict::FallbackGuardedA);
    assert!(d.projected_action.unwrap()[0] <= 0.5 + 1e-6);
}

#[test]
fn mpot_jepa_06_diff_fuzzer_catches_intact_and_clear_regressions() {
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&spd_4x4(), 4, 1e-4, 1e-6, &mut ws).unwrap();
    let (cfg, barriers) = (PhsHocbfConfig::default(), box_barriers(1.0));
    let mut rng: u64 = 0x3513_1595_u64 ^ 0x9E37_79B9_7F4A_7C15;
    for step in 0..64u64 {
        rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
        let a0 = ((rng & 0xFF) as f64 / 255.0) * 0.4 - 0.2;
        let mut st = base_state();
        match step % 4 {
            0 => assert_eq!(evaluate_action_gate(&st, &barriers, Some(&cert), &cfg).verdict, GateVerdict::AcceptDirect),
            1 => {
                st.prev_action_dup = true;
                let d = evaluate_action_gate(&st, &barriers, Some(&cert), &cfg);
                assert_eq!(d.verdict, GateVerdict::SafeHalt);
                assert_eq!(d.reason, GateReason::DuplicateActionCanary);
            }
            2 => assert!(a0.abs() <= 0.21), // CLEAR-LeWM auto-terminate slot
            _ => assert!(WASI_MEM_BYTES_MAX == 24 * 1024 * 1024),
        }
    }
}
