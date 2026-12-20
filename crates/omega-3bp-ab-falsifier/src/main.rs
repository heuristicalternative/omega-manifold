use std::process::ExitCode;
const SCALE: i128 = 1_000_000_000_000;
const SCALE_U: u128 = 1_000_000_000_000;
const SCALE_SQ: u128 = SCALE_U * SCALE_U;
const BOX_BOUND: i128 = 8 * SCALE;
const POLE_GUARD: i128 = SCALE / 4;

#[derive(Clone, Copy, Debug)]
struct Ball { lo: i128, hi: i128 }
impl Ball {
    fn point(v: i128) -> Self { Self { lo: v, hi: v } }
    fn add(self, o: Self) -> Self { Self { lo: self.lo + o.lo, hi: self.hi + o.hi } }
    fn sub(self, o: Self) -> Self { Self { lo: self.lo - o.hi, hi: self.hi - o.lo } }
    fn width(self) -> i128 { self.hi - self.lo }
}
fn isqrt_floor(n: u128) -> u128 {
    let (mut lo, mut hi, mut ans) = (0u128, (1u128 << 64) - 1, 0u128);
    while lo <= hi {
        let mid = lo + (hi - lo) / 2;
        if mid.saturating_mul(mid) <= n { ans = mid; lo = mid + 1; } else { hi = mid - 1; }
    }
    ans
}
fn isqrt_ceil(n: u128) -> u128 { let r = isqrt_floor(n); if r * r == n { r } else { r + 1 } }
fn inv_guarded(x: Ball, err: &'static str) -> Result<Ball, &'static str> {
    if x.lo <= POLE_GUARD && x.hi >= -POLE_GUARD { return Err(err); }
    if x.lo > 0 {
        Ok(Ball { lo: (SCALE_SQ / (x.hi as u128)) as i128, hi: ((SCALE_SQ + (x.lo as u128) - 1) / (x.lo as u128)) as i128 })
    } else {
        let ml = (SCALE_SQ / ((-x.lo) as u128)) as i128;
        let mh = ((SCALE_SQ + ((-x.hi) as u128) - 1) / ((-x.hi) as u128)) as i128;
        Ok(Ball { lo: -mh, hi: -ml })
    }
}
fn solve_theta_ball() -> Ball {
    const ST: u128 = 1_000_000_000;
    let (mut lo, mut hi) = (ST, 11 * ST / 10);
    while hi - lo > 1 {
        let mid = lo + (hi - lo) / 2;
        if 6 * (mid - ST) * (mid + ST).pow(3) < ST * ST * mid * mid { lo = mid; } else { hi = mid; }
    }
    Ball { lo: (lo as i128) * 1000, hi: (hi as i128) * 1000 }
}
fn t_block_ball(a0: Ball, b0: Ball, y: Ball) -> Result<(Ball, Ball), &'static str> {
    let s = Ball { lo: isqrt_floor(((SCALE + y.lo) as u128) * SCALE_U) as i128, hi: isqrt_ceil(((SCALE + y.hi) as u128) * SCALE_U) as i128 };
    let t = inv_guarded(s, "POLE_SQRT")?;
    let d1 = Ball::point(SCALE).sub(t);
    let (mut a, mut b) = (a0.add(d1), b0.add(d1));
    if a.lo < -BOX_BOUND || a.hi > BOX_BOUND || b.lo < -BOX_BOUND || b.hi > BOX_BOUND { return Err("BOX"); }
    b = b.add(inv_guarded(a, "POLE_A")?);
    let d3 = s.sub(Ball::point(2 * SCALE)).add(Ball { lo: 2 * t.lo, hi: 2 * t.hi });
    a = a.add(d3); b = b.add(d3);
    a = a.sub(inv_guarded(b, "POLE_B")?);
    Ok((a.add(d1), b.add(d1)))
}
fn main() -> ExitCode {
    let th = solve_theta_ball();
    let inv_th = inv_guarded(th, "POLE_TH").unwrap();
    let mut mw = 0i128;
    for y in [th, inv_th] {
        let (a, b) = t_block_ball(Ball::point(-SCALE), Ball::point(SCALE), y).unwrap();
        mw = mw.max(a.width()).max(b.width());
    }
    let neg_ok = t_block_ball(Ball::point(-8 * SCALE / 10), Ball::point(SCALE), th).is_err();
    if !neg_ok { return ExitCode::from(5); }
    println!("{{\"ast_hex\":\"0x0M3G::3515::2011::TASK\",\"max_width_ticks\":{mw},\"neg_pole_rejected\":true,\"bd4_status\":\"NEITHER\"}}");
    ExitCode::SUCCESS
}
