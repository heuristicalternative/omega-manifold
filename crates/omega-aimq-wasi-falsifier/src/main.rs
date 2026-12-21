// AST-Hex: 0x0M3G::3496::0794::TASK_ARBBALL_WASI | CHK-AIMQ-163 | v1.81.0-omega
use std::{env, process};

const MAX_LINEAR_MEM_BYTES: usize = 25_165_824;
const PHASE_SUBBIN_BUDGET_NS: u128 = 4_170_000;
const MAX_WORKLIST_SLOTS: usize = 256;
const WORKLIST_SLOT_BYTES: usize = std::mem::size_of::<(f64, f64)>();

#[cfg(not(all(target_arch = "wasm32", target_os = "wasi", target_env = "p2")))]
mod timing {
    use std::time::Instant;
    pub struct Timer(Instant);
    pub fn now() -> Timer { Timer(Instant::now()) }
    impl Timer {
        pub fn elapsed_ns(&self) -> u128 { self.0.elapsed().as_nanos() }
    }
}

#[cfg(all(target_arch = "wasm32", target_os = "wasi", target_env = "p2"))]
mod timing {
    use std::time::SystemTime;
    // wasm32-wasip2: every clock read is isolated here. WASI exposes a realtime
    // clock; if a runtime declines it we report 0 ns and the explicit worklist
    // and linear-memory ceilings below remain the hard termination bound.
    pub struct Timer(SystemTime);
    pub fn now() -> Timer { Timer(SystemTime::now()) }
    impl Timer {
        pub fn elapsed_ns(&self) -> u128 {
            self.0.elapsed().map(|d| d.as_nanos()).unwrap_or(0)
        }
    }
}

fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0c}' => out.push_str("\\f"),
            c if (c as u32) < 0x20 => {
                use std::fmt::Write as _;
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out
}

fn worklist_bytes(slots: usize) -> usize {
    slots.saturating_mul(WORKLIST_SLOT_BYTES)
}

fn within_ceilings(slots: usize) -> bool {
    slots <= MAX_WORKLIST_SLOTS && worklist_bytes(slots) <= MAX_LINEAR_MEM_BYTES
}

#[inline]
fn round_up_f64(x: f64) -> f64 {
    if !x.is_finite() || x == 0.0 { return if x == 0.0 { f64::MIN_POSITIVE } else { x }; }
    if x > 0.0 { f64::from_bits(x.to_bits() + 1) } else { f64::from_bits(x.to_bits() - 1) }
}
#[derive(Clone, Copy, Debug)]
struct ArbBall128 { mid: f64, rad: f64 }
impl ArbBall128 {
    fn from_interval(lo: f64, hi: f64) -> Self {
        let mid = 0.5 * (lo + hi);
        let hw = round_up_f64(0.5 * (hi - lo).abs());
        let re = round_up_f64(mid.abs() * (2.0 * f64::EPSILON));
        Self { mid, rad: round_up_f64(hw + re) }
    }
    fn upper(&self) -> f64 { round_up_f64(self.mid + self.rad) }
    fn lower(&self) -> f64 { -round_up_f64(-self.mid + self.rad) }
    fn contains_zero(&self) -> bool { self.mid.abs() <= self.rad }
    fn add(self, rhs: Self) -> Self { let m = self.mid + rhs.mid; Self { mid: m, rad: round_up_f64(self.rad + rhs.rad + round_up_f64(m.abs() * (2.0 * f64::EPSILON))) } }
    fn sub(self, rhs: Self) -> Self { self.add(Self { mid: -rhs.mid, rad: rhs.rad }) }
    fn mul(self, rhs: Self) -> Self { let m = self.mid * rhs.mid; Self { mid: m, rad: round_up_f64(round_up_f64(self.mid.abs() * rhs.rad + rhs.mid.abs() * self.rad) + round_up_f64(self.rad * rhs.rad) + round_up_f64(m.abs() * (2.0 * f64::EPSILON))) } }
    fn recip(self) -> Result<Self, &'static str> {
        if self.contains_zero() { return Err("POLE_ENCLOSURE_ZERO_IN_DENOMINATOR"); }
        let (a, b) = (1.0 / self.upper(), 1.0 / self.lower());
        Ok(Self::from_interval(a.min(b), a.max(b)))
    }
}
fn run_falsifier(x_min: f64, x_max: f64, alpha: f64, pole_offset: f64, bound_ceiling: f64) -> (bool, &'static str, usize, u128) {
    let t0 = timing::now();
    // Cap capacity by BOTH ceilings explicitly rather than trusting one constant.
    let capacity = MAX_WORKLIST_SLOTS.min(MAX_LINEAR_MEM_BYTES / WORKLIST_SLOT_BYTES);
    let mut stack = Vec::with_capacity(capacity);
    stack.push((x_min, x_max));
    let (ab, pb, cb) = (ArbBall128::from_interval(alpha, alpha), ArbBall128::from_interval(pole_offset, pole_offset), ArbBall128::from_interval(bound_ceiling, bound_ceiling));
    let mut steps = 0usize;
    while let Some((lo, hi)) = stack.pop() {
        steps += 1;
        let el = t0.elapsed_ns();
        if el > PHASE_SUBBIN_BUDGET_NS { return (false, "PHASE_SUBBIN_4170000NS_BUDGET_EXCEEDED", steps, el); }
        let xb = ArbBall128::from_interval(lo, hi);
        let inv = match xb.sub(pb).recip() { Ok(v) => v, Err(c) => return (false, c, steps, t0.elapsed_ns()) };
        let ratio = xb.mul(xb).add(ab).mul(inv).sub(cb);
        if ratio.lower() > 0.0 { return (false, "CONSTRUCTIVE_BOUND_FALSIFIED_STRICT", steps, t0.elapsed_ns()); }
        if ratio.upper() > 0.0 {
            if (hi - lo) <= 1e-12 { return (false, "UNRESOLVED_OUTWARD_BALL_MARGIN", steps, t0.elapsed_ns()); }
            if !within_ceilings(stack.len().saturating_add(2)) {
                return (false, "WORKLIST_MEMORY_CEILING_EXCEEDED", steps, t0.elapsed_ns());
            }
            let m = 0.5 * (lo + hi);
            stack.push((lo, m));
            stack.push((m, hi));
        }
    }
    (true, "VERIFIED_OUTWARD_ARBBALL128_ENCLOSURE", steps, t0.elapsed_ns())
}
fn main() {
    let a: Vec<String> = env::args().collect();
    let cid = a.get(1).map(String::as_str).unwrap_or("CLM-2026-001");
    let (p, st, s, e) = run_falsifier(a.get(2).and_then(|v| v.parse().ok()).unwrap_or(2.0), a.get(3).and_then(|v| v.parse().ok()).unwrap_or(10.0), a.get(4).and_then(|v| v.parse().ok()).unwrap_or(1.0), a.get(5).and_then(|v| v.parse().ok()).unwrap_or(1.0), a.get(6).and_then(|v| v.parse().ok()).unwrap_or(12.0));
    println!(
        "{{\"ast_hex\":\"0x0M3G::3496::0794::TASK_ARBBALL_WASI\",\"claim_id\":\"{}\",\"passed\":{},\"status\":\"{}\",\"subdivisions\":{},\"elapsed_ns\":{},\"mem_ceiling_bytes\":{}}}",
        json_escape(cid), p, json_escape(st), s, e, MAX_LINEAR_MEM_BYTES
    );
    if !p { process::exit(1); }
}
