const U_F64: f64 = 1.110_223_024_625_156_5e-16;

#[inline]
pub fn eta_f64() -> f64 { f64::from_bits(1) }

#[inline]
pub fn abs_f64(x: f64) -> f64 { f64::from_bits(x.to_bits() & 0x7fff_ffff_ffff_ffff) }

#[inline]
pub fn next_up(x: f64) -> f64 {
    if x.is_nan() || x == f64::INFINITY { return x; }
    if x == 0.0 { return eta_f64(); }
    let bits = x.to_bits();
    f64::from_bits(if x > 0.0 { bits + 1 } else { bits - 1 })
}

#[inline]
pub fn next_down(x: f64) -> f64 { -next_up(-x) }

#[inline]
pub fn up_add(a: f64, b: f64) -> f64 { next_up(a + b) }

#[inline]
pub fn down_sub(a: f64, b: f64) -> f64 { next_down(a - b) }

#[inline]
pub fn up_mul(a: f64, b: f64) -> f64 { next_up(a * b) }

#[inline]
pub fn down_mul(a: f64, b: f64) -> f64 { next_down(a * b) }

#[inline]
pub fn up_div(a: f64, b: f64) -> f64 { next_up(a / b) }

#[inline]
pub fn down_div(a: f64, b: f64) -> f64 { next_down(a / b) }

#[inline]
pub fn max_f64(a: f64, b: f64) -> f64 {
    if a.is_nan() || b.is_nan() { f64::NAN } else if a >= b { a } else { b }
}

fn ldexp_exact(mut x: f64, mut exp: i32) -> f64 {
    const POW_512: f64 = f64::from_bits((1023u64 + 512u64) << 52);
    const POW_M512: f64 = f64::from_bits((1023u64 - 512u64) << 52);
    while exp > 511 { x *= POW_512; exp -= 512; }
    while exp < -511 { x *= POW_M512; exp += 512; }
    x * f64::from_bits(((exp + 1023) as u64) << 52)
}

pub fn sqrt_approx(x: f64) -> f64 {
    if x <= 0.0 || !x.is_finite() { return if x == 0.0 { 0.0 } else { f64::NAN }; }
    let mut x_norm = x;
    let mut exp_adj: i32 = 0;
    if x.to_bits() < (1u64 << 52) {
        x_norm *= f64::from_bits((1023u64 + 54u64) << 52);
        exp_adj = -54;
    }
    let nb = x_norm.to_bits();
    let mut e = ((nb >> 52) as i32) - 1023 + exp_adj;
    let mut m = f64::from_bits((nb & 0x000f_ffff_ffff_ffff) | (1023u64 << 52));
    if e.rem_euclid(2) != 0 { m *= 2.0; e -= 1; }
    let mut y = if m < 2.0 { 1.25 } else { 1.75 };
    for _ in 0..7 { y = 0.5 * (y + m / y); }
    ldexp_exact(y, e / 2)
}

pub fn sqrt_interval(x: f64) -> Option<(f64, f64)> {
    if x.is_nan() || x < 0.0 || !x.is_finite() { return None; }
    if x == 0.0 { return Some((0.0, 0.0)); }
    let approx = sqrt_approx(x);
    if !approx.is_finite() || approx <= 0.0 { return None; }
    let mut s_lo = next_down(approx);
    for _ in 0..64 {
        if s_lo == 0.0 || down_div(x, s_lo) >= s_lo { break; }
        s_lo = next_down(s_lo);
    }
    if s_lo > 0.0 && down_div(x, s_lo) < s_lo { return None; }
    let mut s_hi = next_up(approx);
    for _ in 0..64 {
        if !s_hi.is_finite() || up_div(x, s_hi) <= s_hi { break; }
        s_hi = next_up(s_hi);
    }
    if !s_hi.is_finite() || up_div(x, s_hi) > s_hi { return None; }
    Some((s_lo, s_hi))
}

#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ball128 { pub mid: f64, pub rad: f64 }

impl Ball128 {
    pub const ZERO: Self = Self { mid: 0.0, rad: 0.0 };
    #[inline] pub const fn new(mid: f64, rad: f64) -> Self { Self { mid, rad } }
    #[inline] pub const fn exact(mid: f64) -> Self { Self { mid, rad: 0.0 } }
    #[inline] pub fn is_finite(self) -> bool { self.mid.is_finite() && self.rad.is_finite() && self.rad >= 0.0 }
    #[inline] pub fn lo(self) -> f64 { down_sub(self.mid, self.rad) }
    #[inline] pub fn hi(self) -> f64 { up_add(self.mid, self.rad) }
    #[inline] pub fn abs_hi(self) -> f64 { up_add(abs_f64(self.mid), self.rad) }
    #[inline] pub fn neg(self) -> Self { Self { mid: -self.mid, rad: self.rad } }
    #[inline]
    pub fn add(self, rhs: Self) -> Self {
        let m = self.mid + rhs.mid;
        let err_m = up_add(up_mul(abs_f64(m), U_F64), eta_f64());
        Self { mid: m, rad: up_add(up_add(self.rad, rhs.rad), err_m) }
    }
    #[inline] pub fn sub(self, rhs: Self) -> Self { self.add(rhs.neg()) }
    #[inline]
    pub fn mul(self, rhs: Self) -> Self {
        let m = self.mid * rhs.mid;
        let err_m = up_add(up_mul(abs_f64(m), U_F64), eta_f64());
        let r = up_add(
            up_add(up_mul(self.rad, abs_f64(rhs.mid)), up_mul(abs_f64(self.mid), rhs.rad)),
            up_add(up_mul(self.rad, rhs.rad), err_m),
        );
        Self { mid: m, rad: r }
    }
    pub fn div(self, rhs: Self) -> Option<Self> {
        if !self.is_finite() || !rhs.is_finite() { return None; }
        let abs_mb = abs_f64(rhs.mid);
        let lb = down_sub(abs_mb, rhs.rad);
        if lb <= 0.0 || !lb.is_finite() { return None; }
        let den = down_mul(abs_mb, lb);
        if den <= 0.0 || !den.is_finite() { return None; }
        let m = self.mid / rhs.mid;
        let err_m = up_add(up_mul(abs_f64(m), U_F64), eta_f64());
        let num = up_add(up_mul(abs_mb, self.rad), up_mul(abs_f64(self.mid), rhs.rad));
        let out = Self { mid: m, rad: up_add(err_m, up_div(num, den)) };
        if out.is_finite() { Some(out) } else { None }
    }
    pub fn sqrt(self) -> Option<Self> {
        if !self.is_finite() || self.lo() < 0.0 || !self.hi().is_finite() { return None; }
        let (s_lo, _) = sqrt_interval(self.lo())?;
        let (_, s_hi) = sqrt_interval(self.hi())?;
        let m = 0.5 * (s_lo + s_hi);
        let out = Self { mid: m, rad: max_f64(up_add(m, -s_lo), up_add(s_hi, -m)) };
        if out.is_finite() { Some(out) } else { None }
    }
    pub fn from_sym_pair_f32(a: f32, b: f32, input_rad: f64) -> Self {
        let avg = Self::exact(a as f64).add(Self::exact(b as f64)).mul(Self::exact(0.5));
        let asym = up_mul(abs_f64((a as f64) - (b as f64)), 0.5);
        Self { mid: avg.mid, rad: max_f64(up_add(avg.rad, asym), input_rad) }
    }
}
