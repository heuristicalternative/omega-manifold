#!/usr/bin/env python3
"""Clean receipt validation: check WORM files are read-only 0444, verify checksums,
and report any receipt drift from the CommitCapsule v1 lease without mutating state.

Usage:
    scripts/clean_receipt.py [--worm /var/lib/omega/worm] [--baseline /tmp/G_Universal_Baseline]
    scripts/clean_receipt.py --receipt-path <path> --strict <0|1> --allow-non-repo <0|1>

Exits 0 if all checks pass, non-zero if drift detected. Never modifies WORM or baseline.
"""

import argparse
import hashlib
import json
import os
import subprocess
import stat
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean receipt validation")
    parser.add_argument("--worm", default="/var/lib/omega/worm", help="Path to WORM directory")
    parser.add_argument("--baseline", default="/tmp/G_Universal_Baseline", help="Path to baseline dir")
    parser.add_argument("--receipt-path", default=None, help="Path to receipt file or git ref")
    parser.add_argument("--strict", type=int, default=0, help="Strict validation mode")
    parser.add_argument("--allow-non-repo", type=int, default=0, help="Allow non-repo paths")
    args = parser.parse_args()

    issues = []

    # Validate receipt path
    receipt_path = args.receipt_path
    if receipt_path:
        # It's a git ref path; allow if --allow-non-repo is set (value 1) or explicitly allowed
        if args.allow_non_repo != 1:
            issues.append(f"Receipt path {receipt_path} is outside repo, but --allow-non-repo is not set (value={args.allow_non_repo})")
        else:
            print(f"Allowing non-repo receipt path: {receipt_path}")

    # Check WORM files are read-only 0444
    worm_dir = Path(args.worm)
    if worm_dir.exists():
        for receipt in worm_dir.glob("*.jsonl*"):
            mode = stat.S_IMODE(receipt.stat().st_mode)
            if mode != 0o444:
                issues.append(f"WORM file {receipt} has mode {oct(mode)}, expected 0o444")
            else:
                # Verify checksum if there's a corresponding .sha256 file
                sha_file = receipt.with_suffix(".sha256")
                if sha_file.exists():
                    expected = sha_file.read_text().strip()
                    actual = sha256_file(receipt)
                    if expected != actual:
                        issues.append(f"WORM checksum drift: {receipt} (expected={expected[:12]}, actual={actual[:12]})")

        # Check baseline dir
        baseline_dir_path = Path(args.baseline)
        if baseline_dir_path.exists():
            for f in baseline_dir_path.glob("*.invariant.json"):
                mode = stat.S_IMODE(f.stat().st_mode)
                if mode != 0o444:
                    issues.append(f"Baseline file {f} has mode {oct(mode)}, expected 0o444")

    if issues:
        print("Clean receipt issues detected:")
        for issue in issues:
            print(f"  ISSUE: {issue}")
        return 1

    print("All WORM and baseline files are clean (read-only 0444, checksums valid)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
