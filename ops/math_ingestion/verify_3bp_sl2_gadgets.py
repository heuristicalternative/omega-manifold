#!/usr/bin/env python3
from __future__ import annotations
from fractions import Fraction
import json, math, sys

HEX6 = (1, -1, 2, -1, -1, 0)
M_I2 = ((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1)))
M_0 = ((Fraction(1), Fraction(1, 6)), (Fraction(0), Fraction(1)))
M_1 = ((Fraction(1), Fraction(0)), (Fraction(-1, 6), Fraction(1)))
M_0_INV = ((Fraction(1), Fraction(-1, 6)), (Fraction(0), Fraction(1)))
M_1_INV = ((Fraction(1), Fraction(0)), (Fraction(1, 6), Fraction(1)))
GEN = {"0": M_0, "1": M_1, "0^-1": M_0_INV, "1^-1": M_1_INV, "I2": M_I2}

def mmul(a, b):
    return tuple(tuple(a[i][0]*b[0][j] + a[i][1]*b[1][j] for j in range(2)) for i in range(2))

def mpow(m, e: int):
    if e < 0:
        m, e = ((m[1][1], -m[0][1]), (-m[1][0], m[0][0])), -e
    out = M_I2
    for _ in range(e):
        out = mmul(out, m)
    return out

def eval_runs(runs):
    out = M_I2
    for sym, k in runs:
        out = mmul(out, mpow(GEN[sym], k))
    return out

def enforce_training_guard(manifest: dict) -> str:
    lane = manifest.get("intended_lane", "RAW_CORPUS_TRAINING_LANE")
    if lane == "MODEL_TRAINING":
        lane = "RAW_CORPUS_TRAINING_LANE"
    if lane == "PURE_MATH_INVARIANT_LANE":
        return "BOTH" if manifest.get("contains_verbatim_prose", False) else "NEITHER"
    if lane == "PROSE_EXPRESSION_READ_AUDIT_LANE":
        return "FALSE" if manifest.get("bulk_reproduction", False) else "NEITHER"
    if lane == "RAW_CORPUS_TRAINING_LANE":
        return "FALSE" if not manifest.get("ai_training_authorized", False) else "NEITHER"
    return "BOTH"

def verify_commutator_truth_table(corrupt_exponent: bool = False) -> bool:
    exp_a = -7 if corrupt_exponent else -8
    for x in (0, 1):
        for y in (0, 1):
            X, Y = mpow(M_0, x), mpow(M_0, y)
            P = mmul(mpow(M_1, -1), mmul(mpow(X, exp_a), mmul(mpow(M_1, 3), mmul(mpow(X, 3), mpow(M_1, -2)))))
            Q = mmul(mpow(M_1, -2), mmul(mpow(Y, -3), mmul(mpow(M_1, 6), mmul(Y, mpow(M_1, -4)))))
            C = mmul(P, mmul(Q, mmul(mpow(P, -1), mpow(Q, -1))))
            if C != mpow(M_0, x*y):
                return False
            if mmul(M_0, mpow(X, -1)) != mpow(M_0, 1-x) or mmul(X, mmul(Y, mpow(C, -1))) != mpow(M_0, max(x, y)):
                return False
    return True

def verify_64_symbol_expansions() -> bool:
    exp_i2 = [("0", 8), ("1", 12), ("0", 12), ("1", 8), ("0", 12), ("1", 12)]
    exp_l = lambda l, lb: [(l, 10), (lb, 12), (l, 9), (lb, 12), (l, 9), (lb, 12)]
    exp_linv = lambda l, lb: [(l, 2), (lb, 4), (l, 9), (lb, 12), (l, 9), (lb, 10), (l, 12), (lb, 6)]
    return all(sum(k for _, k in r) == 64 and eval_runs(r) == t for r, t in [
        (exp_i2, M_I2), (exp_l("0","1"), M_0), (exp_l("1","0"), M_1),
        (exp_linv("0","1"), M_0_INV), (exp_linv("1","0"), M_1_INV),
    ])

def solve_theta() -> float:
    lo, hi = 1.0, 1.1
    for _ in range(100):
        mid = 0.5*(lo+hi)
        if 6.0*(mid-1.0)*(mid+1.0)**3 - mid*mid < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5*(lo+hi)

def t_block_guarded(z, y):
    a, b = z
    s = math.sqrt(1.0 + y)
    t = 1.0 / s
    a, b = a + (1.0 - t), b + (1.0 - t)
    if max(abs(a), abs(b)) > 8.0 or abs(a) < 0.25:
        raise ValueError("POLE_GUARD_STEP2")
    b = b + 1.0 / a
    d = s - 2.0 + 2.0 * t
    a, b = a + d, b + d
    if max(abs(a), abs(b)) > 8.0 or abs(b) < 0.25:
        raise ValueError("POLE_GUARD_STEP4")
    a = a - 1.0 / b
    return (a + (1.0 - t), b + (1.0 - t))

def main() -> int:
    assert sum(HEX6) == 0
    ok_c = verify_commutator_truth_table(False)
    neg_c = not verify_commutator_truth_table(True)
    ok_64 = verify_64_symbol_expansions()
    th = solve_theta()
    pole_ok = False
    try:
        t_block_guarded((-0.8, 1.0), th)
    except ValueError:
        pole_ok = True
    assert ok_c and neg_c and ok_64 and pole_ok
    print(json.dumps({"ast_hex": "0x0M3G::3515::2002::TASK", "corrupted_commutator_rejected": neg_c, "pole_guard_triggered": pole_ok, "bd4_status": "NEITHER"}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
