# AST-Hex: 0x0M3G::3513::1675::TASK_HS_VAL
# Manifold: [Omega:Layer-S1:Proto:Handshake-Val]
# HEX-6D: [+1, +1, -1, 0, -1, 0] (sum = 0) | Baseline: READ_ONLY_0444
"""Stdlib validator and Delta-G ladder selector for schemas/omega_handshake_v1.schema.json."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops.privacy.eroteme_pii_gate import scan_record_for_leaks

REQUIRED_KEYS = frozenset({
    "schema", "handshake_id", "ast_hex", "hex_6d", "protocol_level",
    "source_paradigm", "target_paradigm", "bd4_ingress_lane",
    "delta_g_estimate", "max_payload_bytes", "privacy_tier",
    "requires_human_ring", "baseline_policy",
})
OPTIONAL_KEYS = frozenset({"cech_h1_estimate", "rollback_token", "nonce_seq", "payload_ref"})
ALLOWED_KEYS = REQUIRED_KEYS | OPTIONAL_KEYS

LEVEL_CAPS = {
    "L0_MARKER": 256,
    "L1_SPORE": 2048,
    "L2_CAPSULE": 16384,
    "L3_PROSE": 65536,
}
PARADIGMS = frozenset({
    "nars", "lean_ir", "smt", "wasi_symplectic",
    "wgsl_jepa", "local_slm", "cloud_llm", "human",
})
RINGS = frozenset({"R0_AUDIT", "R1_STAGING", "R2_REVERSIBLE", "R3_PRIVILEGED"})
PRIVACY_TIERS = frozenset({"CONCEPTUAL_PUBLIC", "LOCAL_PRIVATE"})

HS_ID_RE = re.compile(r"^hs-[a-z0-9-]{4,64}$")
AST_HEX_RE = re.compile(r"^0x0M3G::[0-9]{4}(?::[A-Z0-9_]+)?::[0-9]{4}::[A-Z0-9_]+$")
RBK_RE = re.compile(r"^rbk_[0-9a-f]{64}$")


def select_protocol_level(delta_g: float, ambiguity_high: bool, ring: str) -> str:
    """Negentropic ladder selector (MPOT-HANDSHAKE-01)."""
    if ring == "R3_PRIVILEGED" or ambiguity_high:
        return "L3_PROSE"
    if ring == "R2_REVERSIBLE" or delta_g >= 0.7:
        return "L2_CAPSULE"
    if delta_g >= 0.2:
        return "L1_SPORE"
    return "L0_MARKER"


def validate_handshake(data: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    verdict = "TRUE"

    def fail(msg: str, lane: str = "FALSE") -> None:
        nonlocal verdict
        errors.append(msg)
        if lane == "FALSE" or verdict == "TRUE":
            verdict = lane

    if not isinstance(data, dict):
        return {"ok": False, "bd4_verdict": "FALSE", "errors": ["payload must be a JSON object"]}

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - ALLOWED_KEYS)
    if missing:
        fail(f"missing required keys: {missing}")
    if extra:
        fail(f"unexpected keys: {extra}")

    if data.get("schema") != "omega.handshake.v1":
        fail(f"invalid schema: {data.get('schema')!r}")
    if not isinstance(data.get("handshake_id"), str) or not HS_ID_RE.match(data["handshake_id"]):
        fail(f"invalid handshake_id: {data.get('handshake_id')!r}")
    if not isinstance(data.get("ast_hex"), str) or not AST_HEX_RE.match(data["ast_hex"]):
        fail(f"invalid ast_hex: {data.get('ast_hex')!r}")

    hex_6d = data.get("hex_6d")
    if (
        not isinstance(hex_6d, list)
        or len(hex_6d) != 6
        or any(not isinstance(v, int) or isinstance(v, bool) for v in hex_6d)
        or sum(hex_6d) != 0
    ):
        fail(f"invalid non-zero-sum hex_6d: {hex_6d!r}")

    level = data.get("protocol_level")
    if level not in LEVEL_CAPS:
        fail(f"invalid protocol_level: {level!r}")

    if data.get("source_paradigm") not in PARADIGMS:
        fail(f"invalid source_paradigm: {data.get('source_paradigm')!r}")
    if data.get("target_paradigm") not in PARADIGMS:
        fail(f"invalid target_paradigm: {data.get('target_paradigm')!r}")
    if data.get("bd4_ingress_lane") != "NEITHER":
        fail("bd4_ingress_lane must be NEITHER")
    if data.get("baseline_policy") != "READ_ONLY_0444":
        fail("baseline_policy must be READ_ONLY_0444")

    dg = data.get("delta_g_estimate")
    if not isinstance(dg, (int, float)) or isinstance(dg, bool) or not math.isfinite(dg):
        fail(f"invalid delta_g_estimate: {dg!r}")

    mpb = data.get("max_payload_bytes")
    if not isinstance(mpb, int) or isinstance(mpb, bool) or not (1 <= mpb <= 65536):
        fail(f"invalid max_payload_bytes: {mpb!r}")
    elif level in LEVEL_CAPS and mpb > LEVEL_CAPS[level]:
        fail(f"{level} exceeds cap {LEVEL_CAPS[level]} bytes: got {mpb}")

    cech = data.get("cech_h1_estimate")
    if cech is not None and (
        not isinstance(cech, (int, float)) or isinstance(cech, bool) or not math.isfinite(cech) or cech < 0
    ):
        fail(f"invalid cech_h1_estimate: {cech!r}")

    nonce = data.get("nonce_seq")
    if nonce is not None and (not isinstance(nonce, int) or isinstance(nonce, bool) or nonce < 0):
        fail(f"invalid nonce_seq: {nonce!r}")
    if level == "L1_SPORE" and nonce is None:
        fail("L1_SPORE requires non-null monotonic nonce_seq")

    ring = data.get("requires_human_ring")
    if ring not in RINGS:
        fail(f"invalid requires_human_ring: {ring!r}")

    rbk = data.get("rollback_token")
    if rbk is not None and (not isinstance(rbk, str) or not RBK_RE.match(rbk)):
        fail(f"invalid rollback_token: {rbk!r}")
    if ring == "R2_REVERSIBLE" and rbk is None:
        fail("R2_REVERSIBLE requires rollback_token", lane="BOTH")
    if ring == "R3_PRIVILEGED" and data.get("target_paradigm") != "human":
        fail("R3_PRIVILEGED target_paradigm must be human")

    tier = data.get("privacy_tier")
    if tier not in PRIVACY_TIERS:
        fail(f"invalid privacy_tier: {tier!r}")
    elif tier == "CONCEPTUAL_PUBLIC":
        leaks = scan_record_for_leaks(data)
        if leaks:
            fail(f"CONCEPTUAL_PUBLIC leak violations: {leaks}")

    if "payload_ref" in data and not isinstance(data["payload_ref"], str):
        fail("payload_ref must be a string")

    return {"ok": len(errors) == 0, "bd4_verdict": verdict, "errors": errors}


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate omega.handshake.v1 JSON envelopes")
    ap.add_argument("--input", type=Path, required=True)
    args = ap.parse_args()
    rep = validate_handshake(json.loads(args.input.read_text(encoding="utf-8")))
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0 if rep["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
