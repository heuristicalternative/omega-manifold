#!/usr/bin/env python3
"""AST-Hex: 0x0M3G::3496::0776::TASK_CONFTEST_0444 | CHK-AIMQ-162 | v1.80.1-omega"""
from __future__ import annotations
import hashlib, os, pathlib, stat
from typing import Any
import pytest

DEFAULT_MESH_NODES = {"melusine": "192.0.2.10", "pandora": "192.0.2.20", "cassandra": "192.0.2.30"}
MESH_IP_ENV_PREFIX = "OMEGA_MESH_IP_"

def pytest_addoption(parser: pytest.Parser) -> None:
    for node, default_ip in DEFAULT_MESH_NODES.items():
        parser.addoption(
            f"--{node}-ip", action="store", default=None,
            help=f"Override {node} mesh IP (default: RFC5737 {default_ip}; env {MESH_IP_ENV_PREFIX}{node.upper()})",
        )

def resolve_mesh_nodes(overrides: dict[str, str] | None = None) -> dict[str, str]:
    """Resolve mesh IPs: pytest CLI > environment > RFC5737 TEST-NET-1 defaults."""
    overrides = overrides or {}
    return {
        node: overrides.get(node) or os.environ.get(f"{MESH_IP_ENV_PREFIX}{node.upper()}") or default_ip
        for node, default_ip in DEFAULT_MESH_NODES.items()
    }

def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

@pytest.fixture
def mesh_nodes(pytestconfig: pytest.Config) -> dict[str, str]:
    overrides = {
        node: pytestconfig.getoption(f"{node}_ip")
        for node in DEFAULT_MESH_NODES
        if pytestconfig.getoption(f"{node}_ip")
    }
    return resolve_mesh_nodes(overrides)

@pytest.fixture
def ro_baseline_and_worm_fixture(tmp_path: pathlib.Path) -> Any:
    baseline_dir = tmp_path / "G_Universal_Baseline"
    baseline_dir.mkdir(parents=True, exist_ok=True)
    baseline_sentinel = baseline_dir / "omega_g_baseline_v16_78.invariant.json"
    baseline_sentinel.write_text('{"baseline":"G_Universal_Baseline","version":"v16.78","mode":"READ_ONLY_0444"}\n', encoding="utf-8")
    worm_dir = tmp_path / "worm"
    worm_dir.mkdir(parents=True, exist_ok=True)
    worm_receipt = worm_dir / "chk_aimq_161_seal.jsonl"
    worm_receipt.write_text('{"checkpoint":"CHK-AIMQ-161","ast_hex":"0x0M3G::3496::0775","hex_sum":0}\n', encoding="utf-8")
    os.chmod(baseline_sentinel, 0o444); os.chmod(worm_receipt, 0o444)
    os.chmod(baseline_dir, 0o555); os.chmod(worm_dir, 0o555)
    pre_b, pre_w = sha256_file(baseline_sentinel), sha256_file(worm_receipt)
    yield {"tmp_path": tmp_path, "baseline_dir": baseline_dir, "baseline_sentinel": baseline_sentinel, "worm_dir": worm_dir, "worm_receipt": worm_receipt, "pre_baseline_sha": pre_b, "pre_worm_sha": pre_w}
    assert stat.S_IMODE(baseline_sentinel.stat().st_mode) == 0o444
    assert stat.S_IMODE(worm_receipt.stat().st_mode) == 0o444
    assert sha256_file(baseline_sentinel) == pre_b
    assert sha256_file(worm_receipt) == pre_w
    os.chmod(baseline_dir, 0o755); os.chmod(worm_dir, 0o755); os.chmod(baseline_sentinel, 0o644); os.chmod(worm_receipt, 0o644)
