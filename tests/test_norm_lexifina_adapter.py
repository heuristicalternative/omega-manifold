# AST-Hex: 0x0M3G::3513::1546::TASK_TESTS
# HEX-6D: [+2, -1, -1, +1, -1, 0] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import hashlib, json, os
from pathlib import Path
import pytest
from ops.submanifolds.norm_lexifina_adapter import (
    TROPICAL_RAM_CAP_MIB, adapt_lexifina_file, adapt_lexifina_row,
    build_worm_receipt_anchor, dual_sha256_bytes, render_bounded_prom,
    resolve_mesh_node, route_bd4_lanes, validate_ast_hex, validate_hex_6d,
)
PRE_SHA = "0" * 64

def test_hex_6d_and_ast_hex() -> None:
    assert validate_hex_6d([1, 1, 0, -2, 1, -1]) == [1, 1, 0, -2, 1, -1]
    with pytest.raises(ValueError): validate_hex_6d([1, 1, 1, 0, 0, 0])
    assert validate_ast_hex("0x0M3G::3513::1545::TASK_ADAPTER")
    with pytest.raises(ValueError): validate_ast_hex("0x0M3G::9999::1::BAD")

def test_split_lanes_never_autopromote_binding_law() -> None:
    assert route_bd4_lanes("reference","dangling_ref","proved",["propext","Classical.choice","Quot.sound"],None) == ("NEITHER","NEITHER",0.45,"reference",False)
    assert route_bd4_lanes("reference","dangling_ref","proved",["propext"],"a"*64) == ("TRUE","NEITHER",0.45,"reference",False)

@pytest.mark.parametrize("bad", ["sorryAx","Lean.ofReduceBool","Lean.trustCompiler","native_decide","implemented_by","Unvetted.Axiom"])
def test_negative_axiom_escape_probe(bad: str) -> None:
    r = adapt_lexifina_row({"family":"reference","kind":"dangling_ref","basis":"proved","speclock_ast_hash":"b"*64,"lean4_axioms_used":["propext",bad]}, pre_sha256=PRE_SHA)
    assert (r["bd4_quarantine"]["model_lane"], r["bd4_quarantine"]["binding_law_lane"], r["bd4_quarantine"]["nars_confidence"]) == ("FALSE","FALSE",0.0)

@pytest.mark.parametrize("fam,kind,note", [("logic","conflicting rules",None),("logic","impossible_rule",None),("logic","inverted rule",None),("logic","conflicting_definitions",None),("logic","gap","check scope"),("outdated","held_unconstitutional",None)])
def test_conflicts_route_to_both(fam: str, kind: str, note: str | None) -> None:
    ml, bl, c, _, _ = route_bd4_lanes(fam, kind, "reading", ["propext"], None, bool(note))
    assert (ml, bl) == ("BOTH", "BOTH") and c <= 0.45

def test_legacy_normalization_and_ram_and_hmac() -> None:
    r = adapt_lexifina_row({"family":"structure","kind":"duplicate_designation","basis":"proved"}, pre_sha256=PRE_SHA)
    assert r["lexifina_fault"]["family"] == "reference" and r["lexifina_fault"]["schema_legacy"] is True
    with pytest.raises(ValueError, match="GAP-NORM-01"):
        adapt_lexifina_row({"family":"reference","kind":"x","basis":"proved"}, pre_sha256=PRE_SHA, ram_budget_mib=TROPICAL_RAM_CAP_MIB + 1)
    with pytest.raises(ValueError, match="NON_PRODUCTION_DEV_HMAC"):
        build_worm_receipt_anchor(PRE_SHA, {"ok": True}, hmac_key=b"dev", allow_dev_hmac=False)
    assert build_worm_receipt_anchor(PRE_SHA, {"ok": True}, hmac_key=b"dev", allow_dev_hmac=True)["signature_scheme"] == "NON_PRODUCTION_DEV_HMAC"

def test_dual_sha_prom_file_and_bitemporal_synthetic(tmp_path: Path, ro_baseline_and_worm_fixture: object, monkeypatch: pytest.MonkeyPatch) -> None:
    _ = ro_baseline_and_worm_fixture
    lf = b'{"family":"wording","kind":"missing_word","basis":"reading"}\n'
    assert dual_sha256_bytes(lf)["lf_sha256"] == dual_sha256_bytes(lf.replace(b"\n", b"\r\n"))["lf_sha256"]
    inp = tmp_path / "f.jsonl"
    inp.write_text(json.dumps({"family":"currency","kind":"defunct_body","basis":"mechanical","akn_work_uri":"/us/usc/t40/s486"}) + "\n", encoding="utf-8")
    os.chmod(inp, 0o444)
    pre = hashlib.sha256(inp.read_bytes()).hexdigest()
    out = tmp_path / "out"
    assert adapt_lexifina_file(inp, out)["record_count"] == 1
    assert hashlib.sha256(inp.read_bytes()).hexdigest() == pre
    prom = (out / "omega_norm_lexifina.prom").read_text(encoding="utf-8")
    assert len([ln for ln in prom.splitlines() if ln and not ln.startswith("#")]) == 8 and "s486" not in prom
    # Synthetic addresses only (no real mesh IPs in Git)
    hist = tmp_path / "hist.jsonl"
    hist.write_text("\n".join([
        json.dumps({"node":"melusine","tailscale_ip":"100.64.0.98","valid_from":"2026-01-01","valid_to":"2026-12-10","recorded_at":"2026-01-01T00:00:00Z"}),
        json.dumps({"node":"melusine","tailscale_ip":"100.64.0.99","valid_from":"2026-12-10","valid_to":None,"recorded_at":"2026-12-14T00:00:00Z"}),
    ]) + "\n", encoding="utf-8")
    monkeypatch.delenv("MELUSINE_IP", raising=False)
    assert resolve_mesh_node("melusine", history_path=hist).ip == "100.64.0.99"
    assert resolve_mesh_node("melusine", history_path=hist, as_of="2026-06-01").ip == "100.64.0.98"
    monkeypatch.setenv("MELUSINE_IP", "192.168.1.99")
    assert resolve_mesh_node("melusine", history_path=hist).source == "env"
