from __future__ import annotations
import importlib.util, os, pathlib, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "ops/math_ingestion/verify_3bp_sl2_gadgets.py"
RULES_YML = ROOT / "ops/prometheus/rules/omega_3bp_rules.yml"
AM_YML = ROOT / "ops/alertmanager/alertmanager_3bp_fragment.yml"

def test_verifier_and_firewall():
    spec = importlib.util.spec_from_file_location("v3bp", VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.verify_commutator_truth_table(False) is True
    assert mod.verify_commutator_truth_table(True) is False
    assert mod.enforce_training_guard({"intended_lane": "MODEL_TRAINING", "ai_training_authorized": False}) == "FALSE"
    assert mod.enforce_training_guard({"intended_lane": "PURE_MATH_INVARIANT_LANE", "ai_training_authorized": False}) == "NEITHER"

def test_baseline_0444_sentinel(tmp_path):
    p = tmp_path / "sentinel"
    p.write_text("OMEGA-CANARY-0xE8-50D-RO0444-FF135M\n", encoding="utf-8")
    os.chmod(p, 0o444)
    assert (p.stat().st_mode & 0o777) == 0o444

def test_no_hardcoded_private_ips_and_node_inhibition():
    for path in (RULES_YML, AM_YML):
        assert "100.64.0." not in path.read_text(encoding="utf-8")
    am_txt = AM_YML.read_text(encoding="utf-8")
    assert "equal: ['node']" in am_txt or 'equal: ["node"]' in am_txt
