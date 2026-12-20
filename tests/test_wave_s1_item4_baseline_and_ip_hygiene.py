from __future__ import annotations

import ipaddress
import os
import re
import stat
from pathlib import Path
import pytest

IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
PRIVATE_NETS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("169.254.0.0/16"),
)
WAVE_S1_TESTS = (
    "test_resolve_omega_paths.py",
    "test_make_check_clean_tree.py",
    "test_make_verify_wave_s1_guards_and_tree.py",
    "test_wave_s1_guards_sync.py",
)

def _find_private_ipv4_literals(text: str) -> list[str]:
    hits = []
    for m in IPV4_RE.finditer(text):
        tok = m.group(0)
        try:
            addr = ipaddress.IPv4Address(tok)
        except ipaddress.AddressValueError:
            continue
        if any(addr in net for net in PRIVATE_NETS):
            hits.append(tok)
    return hits

def test_no_hardcoded_private_ips_in_wave_s1_scope() -> None:
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "Makefile",
        root / ".github/workflows/wave-s1-verify.yml",
        *(root / "tests" / name for name in WAVE_S1_TESTS),
    ]
    violations = []
    for p in targets:
        if not p.is_file():
            continue
        hits = _find_private_ipv4_literals(p.read_text(encoding="utf-8", errors="ignore"))
        if hits:
            violations.append(f"{p.relative_to(root)}: {sorted(set(hits))}")
    assert not violations, "\n".join(violations)

def test_g_universal_baseline_files_are_read_only_0444(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    override = os.environ.get("OMEGA_BASELINE_ROOT")
    if not override:
        pytest.skip("Set OMEGA_BASELINE_ROOT to audit live G_Universal_Baseline files")
    base = Path(override)
    if not base.exists():
        pytest.skip(f"OMEGA_BASELINE_ROOT missing: {base}")
    bad = [f"{f}: {oct(stat.S_IMODE(f.stat().st_mode))}" for f in base.rglob("*") if f.is_file() and stat.S_IMODE(f.stat().st_mode) != 0o444]
    assert not bad, "\n".join(bad)
