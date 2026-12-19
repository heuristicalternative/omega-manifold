# AST-Hex: 0x0M3G::3513::1655::DEV_PRIV_TEST
# HEX-6D: [+1, +1, -1, 0, -1, 0] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import json, sys
from pathlib import Path
import pytest
from ops.privacy import eroteme_pii_gate
from ops.privacy.eroteme_pii_gate import scan_record_for_leaks, validate_public_jsonl

@pytest.mark.parametrize("sample,rule", [
    ("contact operator@example.org","email"),
    ("node 100.64.0.99","tailscale_cgnat_ip"),
    ("lan 192.168.1.99","rfc1918_lan_ip"),
    ("lan 10.0.0.5","rfc1918_lan_ip"),
    ("path /home/alice/.config/omega","unix_home_path"),
    (r"path C:\Users\alice\docs","windows_user_path"),
    ("-----BEGIN OPENSSH PRIVATE KEY-----","private_key_pem"),
    ("key nsec1"+"q"*24,"nsec_nostr_secret"),
    ("call +32 2 555 12 34","phone_like"),
])
def test_block_patterns(sample: str, rule: str) -> None:
    assert any(h["rule"] == rule for h in scan_record_for_leaks({"x": [sample]}))

def test_gate_cli_and_seeded_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clean = tmp_path / "c.jsonl"
    clean.write_text(json.dumps({"eroteme_id":"Q1","privacy_tier":"CONCEPTUAL_PUBLIC","question":"range 100.63.0.1"})+"\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["eroteme_pii_gate.py","--input",str(clean)])
    assert eroteme_pii_gate.main() == 0
    bad = tmp_path / "b.jsonl"
    bad.write_text(json.dumps({"eroteme_id":"Q2","privacy_tier":"LOCAL_PRIVATE","question":"SecretToken"})+"\n", encoding="utf-8")
    deny = tmp_path / "d.txt"; deny.write_text("secrettoken\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["eroteme_pii_gate.py","--input",str(bad),"--denylist-file",str(deny)])
    assert eroteme_pii_gate.main() == 3
    rl = Path("manifests/eroteme_question_ledger.jsonl")
    if rl.exists():
        assert validate_public_jsonl(rl)["ok"] is True
