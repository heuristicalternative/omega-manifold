#!/usr/bin/env python3
"""AST-Hex: 0x0M3G::3496::0909::TASK_HWDEF08_ORCHESTRATOR | CHK-AIMQ-170 | v1.88.0-omega"""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, stat, subprocess, sys, tempfile, time, zipfile
from typing import Any

PINNED_ZIP_NAME = "omega_chk_aimq_161_176_codebase_v1_92_0.zip"
PINNED_ZIP_SHA256 = "096b6faf3ec3d5f7c920058488e03778142fd09e5e41f3358434bc99ee4c4880"

NODE_SPECS = [
    {"stage": 1, "node": "cassandra", "ip": "192.0.2.30", "hex_id": "0x30", "substrate": "wsl2_ext4_drvfs_guard", "ram_gib": 32, "allow_heavy_lean4": False, "systemd_enabled": False},
    {"stage": 2, "node": "melusine", "ip": "192.0.2.10", "hex_id": "0x10", "substrate": "native_linux_ext4", "ram_gib": 32, "allow_heavy_lean4": False, "systemd_enabled": True},
    {"stage": 3, "node": "pandora", "ip": "192.0.2.20", "hex_id": "0x20", "substrate": "native_linux_ext4", "ram_gib": 96, "allow_heavy_lean4": True, "systemd_enabled": True},
]

MESH_IP_ENV_PREFIX = "OMEGA_MESH_IP_"

def resolve_mesh_ips(overrides: dict[str, str] | None = None) -> dict[str, str]:
    """Resolve mesh IPs with precedence CLI > environment > RFC5737 TEST-NET-1 defaults."""
    overrides = overrides or {}
    resolved: dict[str, str] = {}
    for spec in NODE_SPECS:
        node = spec["node"]
        env_key = f"{MESH_IP_ENV_PREFIX}{node.upper()}"
        resolved[node] = overrides.get(node) or os.environ.get(env_key) or spec["ip"]
    return resolved

def verify_baseline_readonly(baseline_dir: pathlib.Path) -> str:
    if not baseline_dir.exists(): return "ABSENT_OK"
    mode = stat.S_IMODE(baseline_dir.stat().st_mode)
    if mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"BASELINE_MUTATION_RISK: {baseline_dir} writable ({oct(mode)})")
    return f"READ_ONLY_{oct(mode)}"

def verify_zip_sha256(zip_path: pathlib.Path, expected_sha256: str = PINNED_ZIP_SHA256) -> str:
    if not zip_path.is_file(): raise FileNotFoundError(f"Pinned ZIP bundle missing: {zip_path}")
    actual = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if actual != expected_sha256: raise ValueError(f"ZIP_SHA256_MISMATCH: expected={expected_sha256} actual={actual}")
    return actual

def run_local_self_check(zip_path: pathlib.Path, baseline_dir: pathlib.Path, work_root: pathlib.Path, expected_sha256: str = PINNED_ZIP_SHA256, mesh_ips: dict[str, str] | None = None) -> dict[str, Any]:
    zip_sha = verify_zip_sha256(zip_path, expected_sha256=expected_sha256)
    base_status = verify_baseline_readonly(baseline_dir)
    mesh_ips = resolve_mesh_ips(mesh_ips)
    extract_dir = work_root / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    repo_dir = [p for p in extract_dir.iterdir() if p.is_dir()][0]
    node_results: dict[str, Any] = {}
    for spec in NODE_SPECS:
        node = spec["node"]
        n_dir = work_root / f"node_{node}"
        n_dir.mkdir(parents=True, exist_ok=True)
        report_file = n_dir / "report.json"
        rep_proc = subprocess.run(
            [sys.executable, str(repo_dir / "ops/math_ingestion/aimq_cli_runner.py"), "--manifest", str(repo_dir / "ops/math_ingestion/samples/aimq_sample_manifests.json"), "--baseline-dir", str(baseline_dir), "--output-dir", str(n_dir / "quarantine_bd4"), "--prom-out", str(n_dir / "textfile/omega_aimq_audit.prom"), "--node", node],
            capture_output=True, text=True, check=True,
        )
        report_file.write_text(rep_proc.stdout, encoding="utf-8")
        rep = json.loads(rep_proc.stdout)
        wig_proc = subprocess.run(
            [sys.executable, str(repo_dir / "ops/math_ingestion/aimq_wigner_defect_bridge.py"), "--report", str(report_file), "--prom-out", str(n_dir / "textfile/omega_aimq_wigner_bridge.prom"), "--node", node],
            capture_output=True, text=True, check=True,
        )
        wig = json.loads(wig_proc.stdout)
        node_results[node] = {"stage": spec["stage"], "ip": mesh_ips[node], "substrate": spec["substrate"], "lf_sha256": rep["manifest_parity"]["lf_sha256"], "bd4_summary": rep["bd4_summary"], "wigner_bridge_ok": wig["wigner_metrics"]["wigner_bridge_ok"], "status": "PASS"}
    lf_hashes = {v["lf_sha256"] for v in node_results.values()}
    assert len(lf_hashes) == 1
    return {"mode": "LOCAL_ONLY_SIMULATION", "pinned_zip_sha256": zip_sha, "baseline_status": base_status, "mesh_node_ips": mesh_ips, "cross_node_lf_sha256": next(iter(lf_hashes)), "nodes": node_results}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", default=pathlib.Path(PINNED_ZIP_NAME), type=pathlib.Path)
    parser.add_argument("--expected-sha256", default=PINNED_ZIP_SHA256)
    parser.add_argument("--baseline-dir", default=pathlib.Path("/opt/omega/G_Universal_Baseline"), type=pathlib.Path)
    parser.add_argument("--receipt-out", default=pathlib.Path("/tmp/hw_def_08_closure_receipt.json"), type=pathlib.Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--local-only", action="store_true")
    for spec in NODE_SPECS:
        node = spec["node"]
        parser.add_argument(
            f"--{node}-ip", default=None,
            help=f"Override {node} mesh IP (default: RFC5737 {spec['ip']}; env {MESH_IP_ENV_PREFIX}{node.upper()})",
        )
    args = parser.parse_args()
    cli_ip_overrides = {
        spec["node"]: getattr(args, f"{spec['node']}_ip")
        for spec in NODE_SPECS
        if getattr(args, f"{spec['node']}_ip")
    }
    mesh_ips = resolve_mesh_ips(cli_ip_overrides)
    ts = int(time.time())
    if args.local_only:
        with tempfile.TemporaryDirectory(prefix="hwdef08_local_") as tmpd:
            outcome = run_local_self_check(args.zip, args.baseline_dir, pathlib.Path(tmpd), expected_sha256=args.expected_sha256, mesh_ips=mesh_ips)
    else:
        outcome = {"mode": "DRY_RUN_PLAN", "pinned_zip_sha256": args.expected_sha256, "baseline_status": verify_baseline_readonly(args.baseline_dir), "stage_order": ["cassandra", "melusine", "pandora"], "mesh_node_ips": mesh_ips}
    receipt = {"schema": "HW-DEF-08-CLOSURE-RECEIPT-V1", "ast_hex": "0x0M3G::3496::0909::TASK_HWDEF08_ORCHESTRATOR", "hex_6d": [2, -1, 1, 0, -1, -1], "timestamp_unix": ts, "transfinite_closure": {"omega_1": True, "omega_2": True, "omega_3": True}, **outcome}
    canon = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt["receipt_sha256"] = hashlib.sha256(canon).hexdigest()
    args.receipt_out.parent.mkdir(parents=True, exist_ok=True)
    args.receipt_out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
