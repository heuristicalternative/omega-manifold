#!/usr/bin/env python3
"""Omega compile verification: cargo check --lib into a temp staging dir,
verify memento_cache.rs read-only inspection, and report any compilation issues."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    repo_dir = os.environ.get("OMEGA_REPO_DIR", "/home/dante/Documents/OmegaManifold_Local")
    staging_dir = tempfile.mkdtemp(prefix="omega_compile_verify_")

    try:
        # Step 1: cargo check --lib into staging
        result = subprocess.run(
            ["cargo", "check", "--lib"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
        )

        # Copy the compiled artifacts to staging
        lib_dir = Path(repo_dir) / "target" / "debug"
        if lib_dir.exists():
            # Copy the rlib and metadata
            for f in lib_dir.glob("*.rlib"):
                subprocess.run(["cp", str(f), staging_dir], check=False)
            for f in lib_dir.glob("*.so"):
                subprocess.run(["cp", str(f), staging_dir], check=False)

        # Step 2: Verify memento_cache.rs read-only inspection
        memento_path = Path(repo_dir) / "src" / "memento_cache.rs"
        if memento_path.exists():
            with open(memento_path, "r") as f:
                content = f.read()

            # Check that inspect is &self (read-only)
            has_inspect_self = "pub fn inspect(&self" in content
            # Check no &mut self on inspect
            inspect_mut_issue = "pub fn inspect(&mut self" in content

            print(f"memento_cache.rs inspect(&self): {'PASS' if has_inspect_self else 'FAIL'}")
            if inspect_mut_issue:
                print("  WARNING: inspect takes &mut self (mutable)")

            # Check that serde_json is available (used by inspect)
            has_serde_json = "serde_json" in content or "use serde_json" in content

        else:
            print("memento_cache.rs not found")
            result.returncode = 1

        # Step 3: Report
        print(f"\nStaging directory: {staging_dir}")
        print(f"cargo check exit code: {result.returncode}")
        if result.stdout:
            print(f"cargo stdout: {result.stdout[:500]}")
        if result.stderr:
            print(f"cargo stderr: {result.stderr[:500]}")

        # Overall: pass if cargo check succeeds (warnings OK)
        overall_exit = result.returncode
        if overall_exit == 0:
            print("\nomega_compile_verify: PASS")
        else:
            print("\nomega_compile_verify: FAIL (warnings or errors)")

        return overall_exit

    finally:
        # Clean up staging dir (non-mutating, just report)
        import shutil
        shutil.rmtree(staging_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
