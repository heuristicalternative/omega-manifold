#![cfg_attr(not(feature = "std"), no_std)]

pub mod ball128;
pub mod phs_hocbf;
pub mod sadl_whitening;

pub const WASI_MEM_BYTES_MAX: usize = 24 * 1024 * 1024;
pub const PHASE_SUBBIN_NS_MAX: u64 = 4_170_000;

pub use ball128::Ball128;
pub use phs_hocbf::{
    evaluate_action_gate, BarrierRow, GateDecision, GateReason, GateVerdict, PhsHocbfConfig,
    PhsState, MAX_ACT, MAX_BARRIERS,
};
pub use sadl_whitening::{
    certify_sadl_cov_f32, SadlCertError, SadlWhiteningCert, VerifierWorkspace, MAX_DIM,
};

#[cfg(all(not(feature = "std"), not(test)))]
#[panic_handler]
fn panic(_info: &core::panic::PanicInfo) -> ! {
    loop {}
}
