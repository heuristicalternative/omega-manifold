#[cfg(feature = "std")]
fn main() {
    use omega_jepa_gate_wasi::{
        certify_sadl_cov_f32, evaluate_action_gate, Ball128, BarrierRow, PhsHocbfConfig,
        PhsState, VerifierWorkspace, MAX_ACT, PHASE_SUBBIN_NS_MAX, WASI_MEM_BYTES_MAX,
    };
    use std::time::Instant;
    let t0 = Instant::now();
    let cov_f32: [f32; 16] = [2.0,0.2,0.0,0.0, 0.2,1.5,0.1,0.0, 0.0,0.1,1.0,0.0, 0.0,0.0,0.0,0.8];
    let mut ws = Box::new(VerifierWorkspace::zeroed());
    let cert = certify_sadl_cov_f32(&cov_f32, 4, 1e-4, 1e-6, &mut ws).expect("SPD cov");
    let mut row = BarrierRow { a: [Ball128::ZERO; MAX_ACT], b: Ball128::exact(0.5) };
    row.a[0] = Ball128::exact(1.0);
    let state = PhsState {
        act_dim: 2, u_direct: [0.2,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0],
        u_prev: [0.0; MAX_ACT], input_rad: 1e-6, temp_c: Ball128::exact(62.0),
        temp_drift_kps: Ball128::exact(0.10), nroei_res: Ball128::exact(1.4),
        hamiltonian: Ball128::exact(25.0), prev_action_dup: false, elapsed_ns: t0.elapsed().as_nanos() as u64,
    };
    let d = evaluate_action_gate(&state, &[row], Some(&cert), &PhsHocbfConfig::default());
    println!("verdict={:?} reason={:?} kappa2_hi={:.4} ws_bytes={} mem_cap={} elapsed_ns={} subbin_cap={}",
        d.verdict, d.reason, cert.kappa2_hi, core::mem::size_of::<VerifierWorkspace>(), WASI_MEM_BYTES_MAX, state.elapsed_ns, PHASE_SUBBIN_NS_MAX);
}
#[cfg(not(feature = "std"))] fn main() {}
