# AST-Hex: 0x0M3G::3513::1584::TASK_COMMIT_GATE
# HEX-6D: [+1, +1, 0, -2, +1, -1] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path
from typing import Any
RBK_RE = re.compile(r"^rbk_[0-9a-f]{64}$")

def lf_sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()

def compute_tree_manifest(target_dir: Path) -> tuple[str, dict[str, str]]:
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Target directory not found: {target_dir}")
    entries = {p.relative_to(target_dir).as_posix(): lf_sha256_file(p) for p in sorted(target_dir.rglob("*")) if p.is_file() and ".git" not in p.parts}
    return hashlib.sha256("\n".join(f"{k}:{v}" for k, v in sorted(entries.items())).encode("utf-8")).hexdigest(), entries

def verify_capsule(capsule: dict[str, Any], target_dir: Path) -> dict[str, Any]:
    errors, verdict = [], "TRUE"
    if capsule.get("schema") != "omega.commit_capsule.v1":
        errors.append(f"Unsupported schema: {capsule.get('schema')!r}"); verdict = "FALSE"
    inv = capsule.get("invariants", {})
    if inv.get("baseline_policy") != "READ_ONLY_0444":
        errors.append("baseline_policy must be READ_ONLY_0444"); verdict = "FALSE"
    h = inv.get("hex_6d", [])
    if not isinstance(h, list) or len(h) != 6 or sum(h) != 0:
        errors.append(f"Invalid non-zero-sum hex_6d: {h!r}"); verdict = "FALSE"
    rbk = capsule.get("rollback_token", "")
    if not isinstance(rbk, str) or not RBK_RE.match(rbk):
        errors.append(f"Invalid rollback_token format: {rbk!r}"); verdict = "FALSE"
    live_sha, live_files = compute_tree_manifest(target_dir)
    lease = capsule.get("lease", {})
    missing = sorted(set(lease.get("expected_siblings", [])) - set(live_files.keys()))
    if missing:
        errors.append(f"Missing expected siblings on disk: {missing}")
        if verdict == "TRUE": verdict = "BOTH"
    exp = lease.get("base_tree_sha256")
    if exp and exp != live_sha:
        errors.append(f"OCC tree drift (BD4 BOTH): expected={exp} live={live_sha}")
        if verdict == "TRUE": verdict = "BOTH"
    elif not exp:
        errors.append("Missing base_tree_sha256 lease anchor")
        if verdict == "TRUE": verdict = "NEITHER"
    if inv.get("preserve_unlisted_siblings", True):
        for op in capsule.get("ops", []):
            if op.get("op") == "delete":
                errors.append(f"Delete op blocked: {op.get('path')}"); verdict = "FALSE"
    return {"ok": not errors, "bd4_verdict": verdict, "live_tree_sha256": live_sha, "live_file_count": len(live_files), "errors": errors}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--capsule", type=Path)
    ap.add_argument("--target-dir", type=Path, required=True)
    ap.add_argument("--print-manifest", action="store_true")
    a = ap.parse_args()
    if a.print_manifest:
        s, f = compute_tree_manifest(a.target_dir)
        print(json.dumps({"base_tree_sha256": s, "expected_siblings": sorted(f), "files": f}, indent=2))
        return 0
    if not a.capsule: ap.error("--capsule required")
    r = verify_capsule(json.loads(a.capsule.read_text(encoding="utf-8")), a.target_dir)
    print(json.dumps(r, indent=2, sort_keys=True))
    return 0 if r["ok"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
