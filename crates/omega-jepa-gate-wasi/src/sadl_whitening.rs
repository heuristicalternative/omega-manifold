use crate::ball128::{abs_f64, down_div, down_sub, sqrt_approx, sqrt_interval, up_add, up_div, Ball128};

#[cfg(not(feature = "dim64"))] pub const MAX_DIM: usize = 32;
#[cfg(feature = "dim64")] pub const MAX_DIM: usize = 64;

pub struct VerifierWorkspace {
    pub cov_ball: [[Ball128; MAX_DIM]; MAX_DIM],
    pub q_approx: [[f64; MAX_DIM]; MAX_DIM],
    pub jacobi: [[f64; MAX_DIM]; MAX_DIM],
    pub b_ball: [[Ball128; MAX_DIM]; MAX_DIM],
    pub eq_ball: [[Ball128; MAX_DIM]; MAX_DIM],
    pub tmp_ball: [[Ball128; MAX_DIM]; MAX_DIM],
}

impl VerifierWorkspace {
    pub const fn zeroed() -> Self {
        Self {
            cov_ball: [[Ball128::ZERO; MAX_DIM]; MAX_DIM],
            q_approx: [[0.0; MAX_DIM]; MAX_DIM],
            jacobi: [[0.0; MAX_DIM]; MAX_DIM],
            b_ball: [[Ball128::ZERO; MAX_DIM]; MAX_DIM],
            eq_ball: [[Ball128::ZERO; MAX_DIM]; MAX_DIM],
            tmp_ball: [[Ball128::ZERO; MAX_DIM]; MAX_DIM],
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SadlCertError {
    DimensionOutOfBounds, NonFiniteInput, OrthogonalityDefectTooLarge,
    NotStrictlyPositiveDefinite, ArithmeticOverflow,
}

#[derive(Clone, Copy, Debug)]
pub struct SadlWhiteningCert {
    pub dim: usize, pub ridge_used: f32, pub ortho_eps_inf: f64,
    pub lambda_min_lo: f64, pub lambda_max_hi: f64, pub kappa2_hi: f64,
    pub whitening_amp_hi: f64, pub asym_max_abs: f64,
}

fn run_jacobi_approx(n: usize, ws: &mut VerifierWorkspace, max_sweeps: usize) {
    for i in 0..n { for j in 0..n { ws.q_approx[i][j] = if i == j { 1.0 } else { 0.0 }; } }
    for _ in 0..max_sweeps {
        let mut changed = false;
        for p in 0..n {
            for q in (p + 1)..n {
                let apq = ws.jacobi[p][q];
                let scale = abs_f64(ws.jacobi[p][p]) + abs_f64(ws.jacobi[q][q]) + 1e-30;
                if abs_f64(apq) <= 1e-15 * scale { continue; }
                changed = true;
                let tau = (ws.jacobi[q][q] - ws.jacobi[p][p]) / (2.0 * apq);
                let t = if abs_f64(tau) > 1e15 { 0.5 / tau } else {
                    let root = sqrt_approx(1.0 + tau * tau);
                    if tau >= 0.0 { 1.0 / (tau + root) } else { -1.0 / (-tau + root) }
                };
                let c = 1.0 / sqrt_approx(1.0 + t * t);
                let s = t * c;
                let app = ws.jacobi[p][p]; let aqq = ws.jacobi[q][q];
                ws.jacobi[p][p] = app - t * apq; ws.jacobi[q][q] = aqq + t * apq;
                ws.jacobi[p][q] = 0.0; ws.jacobi[q][p] = 0.0;
                for r in 0..n {
                    if r != p && r != q {
                        let arp = ws.jacobi[r][p]; let arq = ws.jacobi[r][q];
                        let nrp = c * arp - s * arq; let nrq = s * arp + c * arq;
                        ws.jacobi[r][p] = nrp; ws.jacobi[p][r] = nrp;
                        ws.jacobi[r][q] = nrq; ws.jacobi[q][r] = nrq;
                    }
                }
                for r in 0..n {
                    let qrp = ws.q_approx[r][p]; let qrq = ws.q_approx[r][q];
                    ws.q_approx[r][p] = c * qrp - s * qrq;
                    ws.q_approx[r][q] = s * qrp + c * qrq;
                }
            }
        }
        if !changed { break; }
    }
}

pub fn certify_sadl_cov_f32(
    cov_f32: &[f32], n: usize, ridge_f32: f32, input_rad: f64, ws: &mut VerifierWorkspace,
) -> Result<SadlWhiteningCert, SadlCertError> {
    if n == 0 || n > MAX_DIM || cov_f32.len() < n * n { return Err(SadlCertError::DimensionOutOfBounds); }
    if !ridge_f32.is_finite() || ridge_f32 < 0.0 || !input_rad.is_finite() || input_rad < 0.0 {
        return Err(SadlCertError::NonFiniteInput);
    }
    let ridge_ball = Ball128::exact(ridge_f32 as f64);
    let mut asym_max_abs = 0.0_f64;
    for i in 0..n {
        for j in i..n {
            let a = cov_f32[i * n + j]; let b = cov_f32[j * n + i];
            if !a.is_finite() || !b.is_finite() { return Err(SadlCertError::NonFiniteInput); }
            let diff = abs_f64((a as f64) - (b as f64));
            if diff > asym_max_abs { asym_max_abs = diff; }
            let mut entry = Ball128::from_sym_pair_f32(a, b, input_rad);
            if i == j { entry = entry.add(ridge_ball); }
            if !entry.is_finite() { return Err(SadlCertError::ArithmeticOverflow); }
            ws.cov_ball[i][j] = entry; ws.cov_ball[j][i] = entry;
            ws.jacobi[i][j] = entry.mid; ws.jacobi[j][i] = entry.mid;
        }
    }
    run_jacobi_approx(n, ws, 16);
    let mut eps_q = 0.0_f64;
    for i in 0..n {
        let mut row_sum = 0.0_f64;
        for j in 0..n {
            let mut acc = if i == j { Ball128::exact(-1.0) } else { Ball128::ZERO };
            for k in 0..n { acc = acc.add(Ball128::exact(ws.q_approx[k][i]).mul(Ball128::exact(ws.q_approx[k][j]))); }
            if !acc.is_finite() { return Err(SadlCertError::ArithmeticOverflow); }
            ws.eq_ball[i][j] = acc;
            row_sum = up_add(row_sum, acc.abs_hi());
        }
        if row_sum > eps_q { eps_q = row_sum; }
    }
    if !eps_q.is_finite() || eps_q >= 1.0 { return Err(SadlCertError::OrthogonalityDefectTooLarge); }
    for i in 0..n {
        for j in 0..n {
            let mut acc = Ball128::ZERO;
            for k in 0..n { acc = acc.add(ws.cov_ball[i][k].mul(Ball128::exact(ws.q_approx[k][j]))); }
            if !acc.is_finite() { return Err(SadlCertError::ArithmeticOverflow); }
            ws.tmp_ball[i][j] = acc;
        }
    }
    for i in 0..n {
        for j in i..n {
            let mut acc = Ball128::ZERO;
            for k in 0..n { acc = acc.add(Ball128::exact(ws.q_approx[k][i]).mul(ws.tmp_ball[k][j])); }
            if !acc.is_finite() { return Err(SadlCertError::ArithmeticOverflow); }
            ws.b_ball[i][j] = acc; ws.b_ball[j][i] = acc;
        }
    }
    let mut theta_min_lo = f64::INFINITY;
    let mut theta_max_hi = f64::NEG_INFINITY;
    for i in 0..n {
        let mut rad_off = 0.0_f64;
        for j in 0..n { if j != i { rad_off = up_add(rad_off, ws.b_ball[i][j].abs_hi()); } }
        let d_lo = down_sub(ws.b_ball[i][i].lo(), rad_off);
        let d_hi = up_add(ws.b_ball[i][i].hi(), rad_off);
        if !d_lo.is_finite() || !d_hi.is_finite() { return Err(SadlCertError::ArithmeticOverflow); }
        if d_lo < theta_min_lo { theta_min_lo = d_lo; }
        if d_hi > theta_max_hi { theta_max_hi = d_hi; }
    }
    if theta_min_lo <= 0.0 { return Err(SadlCertError::NotStrictlyPositiveDefinite); }
    let sig_sq_lo = down_sub(1.0, eps_q);
    let sig_sq_hi = up_add(1.0, eps_q);
    if sig_sq_lo <= 0.0 || !sig_sq_hi.is_finite() { return Err(SadlCertError::OrthogonalityDefectTooLarge); }
    let lambda_min_lo = down_div(theta_min_lo, sig_sq_hi);
    let lambda_max_hi = up_div(theta_max_hi, sig_sq_lo);
    if lambda_min_lo <= 0.0 || !lambda_max_hi.is_finite() { return Err(SadlCertError::NotStrictlyPositiveDefinite); }
    let kappa2_hi = up_div(lambda_max_hi, lambda_min_lo);
    let (_, whitening_amp_hi) = sqrt_interval(kappa2_hi).ok_or(SadlCertError::ArithmeticOverflow)?;
    Ok(SadlWhiteningCert {
        dim: n, ridge_used: ridge_f32, ortho_eps_inf: eps_q, lambda_min_lo,
        lambda_max_hi, kappa2_hi, whitening_amp_hi, asym_max_abs,
    })
}
