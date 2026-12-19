from __future__ import annotations
import json
from typing import Iterable, Sequence

def braid_history_check(actions: Sequence[Sequence[float]]) -> dict:
    dup_pairs = []
    levy_area = 0.0
    for i in range(1, len(actions)):
        prev, curr = actions[i - 1], actions[i]
        if list(prev) == list(curr):
            dup_pairs.append(i)
        if len(prev) >= 2 and len(curr) >= 2:
            levy_area += 0.5 * (prev[0] * curr[1] - prev[1] * curr[0])
    return {
        "bd4_lane": "BOTH" if dup_pairs else "NEITHER",
        "duplicate_indices": dup_pairs,
        "step2_levy_area": round(levy_area, 6),
        "braid_ok": len(dup_pairs) == 0,
    }

def weave_modality_sheaf(present_modalities: Iterable[str], required: Sequence[str], base_conf: float = 0.9) -> dict:
    present = set(present_modalities)
    missing = [m for m in required if m not in present]
    ratio = len(present & set(required)) / max(len(required), 1)
    return {
        "bd4_lane": "NEITHER" if missing else "TRUE",
        "missing_sections": missing,
        "discounted_confidence": round(base_conf * ratio, 4),
    }

def weave_sadl_wigner_gate(eff_rank: float, kappa2_hi: float, rmt_r: float, wigner_uw: float) -> dict:
    checks = {
        "eff_rank_positive": eff_rank > 1.0,
        "kappa2_bounded": kappa2_hi <= 1.0e6,
        "rmt_spacing_ok": rmt_r >= 0.43,
        "wigner_uw_ok": wigner_uw <= 1.25,
    }
    return {
        "bd4_lane": "NEITHER" if not all(checks.values()) else "TRUE",
        "checks": checks,
    }

if __name__ == "__main__":
    sample = {
        "braid": braid_history_check([[0.1, 0.0], [0.2, 0.1], [0.2, 0.1]]),
        "sheaf": weave_modality_sheaf(["vision", "text"], ["vision", "audio", "text"]),
        "weave": weave_sadl_wigner_gate(15.7373, 2.5888, 0.53, 1.05),
    }
    print(json.dumps(sample, indent=2))

def cc09_replan_guard(max_koopman_rho: float, hatano_sasa_excess: float, max_excess: float = 0.0) -> dict:
    rho_ok = (0.0 <= max_koopman_rho < 1.0)
    diss_ok = (hatano_sasa_excess <= max_excess)
    ok = rho_ok and diss_ok
    return {
        "bd4_lane": "TRUE" if ok else "NEITHER",
        "replan_required": not ok,
        "checks": {"koopman_rho_lt_1": rho_ok, "hatano_sasa_bounded": diss_ok},
    }
