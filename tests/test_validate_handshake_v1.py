# AST-Hex: 0x0M3G::3513::1676::DEV_HS_TEST
# Manifold: [Omega:Layer-S1:Proto:Handshake-Test]
# HEX-6D: [+2, -1, -1, +1, -1, 0] (sum = 0) | Baseline: READ_ONLY_0444

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ops.ci.validate_handshake_v1 import (
    ALLOWED_KEYS,
    REQUIRED_KEYS,
    select_protocol_level,
    validate_handshake,
)


def _base_hs(**overrides: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema": "omega.handshake.v1",
        "handshake_id": "hs-norm-nars-001",
        "ast_hex": "0x0M3G::3513:NORM::1675::TASK_HS_VAL",
        "hex_6d": [1, 1, -1, 0, -1, 0],
        "protocol_level": "L1_SPORE",
        "source_paradigm": "nars",
        "target_paradigm": "wasi_symplectic",
        "bd4_ingress_lane": "NEITHER",
        "delta_g_estimate": 0.42,
        "max_payload_bytes": 1024,
        "privacy_tier": "CONCEPTUAL_PUBLIC",
        "requires_human_ring": "R1_STAGING",
        "baseline_policy": "READ_ONLY_0444",
        "nonce_seq": 7,
    }
    d.update(overrides)
    return d


def test_schema_file_parity() -> None:
    sp = Path("schemas/omega_handshake_v1.schema.json")
    schema = json.loads(sp.read_text(encoding="utf-8"))
    assert set(schema["required"]) == REQUIRED_KEYS
    assert set(schema["properties"].keys()) == ALLOWED_KEYS


def test_valid_levels_pass() -> None:
    assert validate_handshake(_base_hs())["bd4_verdict"] == "TRUE"
    assert validate_handshake(_base_hs(protocol_level="L0_MARKER", max_payload_bytes=128, nonce_seq=None))["ok"]
    assert validate_handshake(_base_hs(
        protocol_level="L2_CAPSULE", max_payload_bytes=4096,
        requires_human_ring="R2_REVERSIBLE", rollback_token="rbk_" + "a" * 64,
    ))["ok"]
    assert validate_handshake(_base_hs(
        protocol_level="L3_PROSE", max_payload_bytes=16384,
        requires_human_ring="R3_PRIVILEGED", target_paradigm="human",
    ))["ok"]


@pytest.mark.parametrize(
    ("overrides", "expected_lane"),
    [
        ({"max_payload_bytes": 4096}, "FALSE"),
        ({"nonce_seq": None}, "FALSE"),
        ({"bd4_ingress_lane": "TRUE"}, "FALSE"),
        ({"hex_6d": [1, 1, 1, 0, 0, 0]}, "FALSE"),
        ({"requires_human_ring": "R3_PRIVILEGED", "target_paradigm": "cloud_llm"}, "FALSE"),
        ({"requires_human_ring": "R2_REVERSIBLE"}, "BOTH"),
        ({"payload_ref": "contact operator@example.org"}, "FALSE"),
        ({"payload_ref": "peer 100.64.0.99"}, "FALSE"),
        ({"baseline_policy": "READ_WRITE"}, "FALSE"),
    ],
)
def test_fail_closed_guards(overrides: dict[str, Any], expected_lane: str) -> None:
    res = validate_handshake(_base_hs(**overrides))
    assert res["ok"] is False
    assert res["bd4_verdict"] == expected_lane


def test_delta_g_ladder_selector() -> None:
    assert select_protocol_level(0.05, False, "R0_AUDIT") == "L0_MARKER"
    assert select_protocol_level(0.4, False, "R1_STAGING") == "L1_SPORE"
    assert select_protocol_level(0.8, False, "R1_STAGING") == "L2_CAPSULE"
    assert select_protocol_level(0.1, False, "R2_REVERSIBLE") == "L2_CAPSULE"
    assert select_protocol_level(0.1, True, "R1_STAGING") == "L3_PROSE"
    assert select_protocol_level(0.1, False, "R3_PRIVILEGED") == "L3_PROSE"
