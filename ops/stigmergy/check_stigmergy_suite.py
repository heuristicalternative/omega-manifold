#!/usr/bin/env python3
"""Unified read-only stigmergy suite runner.

Runs the existing validators and test suites from ops/stigmergy,
reports a compact JSON summary on stdout, and never mutates state.

Usage:
    python3 ops/stigmergy/check_stigmergy_suite.py [--dream-queue <path>]

Exit code is the combined exit status of all sub-checks.
"""

import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path


# Resolve paths relative to this script's location
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_STIGMERGY_DIR = _SCRIPT_DIR
_REPO_ROOT = os.path.dirname(os.path.dirname(_SCRIPT_DIR))
_VALIDATOR_SCRIPT = os.path.join(_STIGMERGY_DIR, "validate_hitl_backlog.py")
_HITL_BACKLOG = os.path.join(_STIGMERGY_DIR, "hitl_backlog.jsonl")
_DREAM_DIGEST_MODULE = os.path.join(_STIGMERGY_DIR, "dream_queue_digest.py")


def run_validator() -> dict:
    """Run validate_hitl_backlog.py on the HITL backlog file.

    Returns {"ok": bool, "exit_code": int}.
    """
    if not os.path.isfile(_HITL_BACKLOG):
        return {"ok": False, "exit_code": 1, "reason": "hitl_backlog.jsonl not found"}

    result = subprocess.run(
        [sys.executable, _VALIDATOR_SCRIPT, _HITL_BACKLOG],
        capture_output=True,
        text=True,
    )
    return {"ok": result.returncode == 0, "exit_code": result.returncode}


def run_unittests() -> dict:
    """Run unittest discovery in ops/stigmergy.

    Returns {"ok": bool, "tests_ran": int, "test_failures": int, "exit_code": int}.
    """
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            _STIGMERGY_DIR,
            "-t",
            _STIGMERGY_DIR,
            "-p",
            "test_*.py",
        ],
        capture_output=True,
        text=True,
        cwd=_REPO_ROOT,
        env={**os.environ, "PYTHONPATH": _REPO_ROOT},
    )
    stderr = result.stderr or ""
    # Count tests ran from unittest's "Ran N tests in X.XXXs" line
    tests_ran = 0
    for line in stderr.splitlines():
        if "Ran" in line and "tests" in line:
            try:
                ran_val = line.split("Ran")[1].split("tests")[0].strip()
                tests_ran = int(ran_val)
            except (ValueError, IndexError):
                tests_ran = 0
            break
    # Count failures + errors from stderr
    test_failures = sum(
        1 for line in stderr.splitlines()
        if line.strip().startswith("FAIL:") or line.strip().startswith("ERROR:")
    )
    ok = result.returncode == 0 and test_failures == 0
    return {"ok": ok, "tests_ran": tests_ran, "test_failures": test_failures, "exit_code": result.returncode}


def run_dream_digest(dream_queue_path: str) -> dict:
    """Run dream_queue_digest read-only on the given path.

    Returns {"ok": bool, "digest": dict_or_null, "exit_code": int}.
    """
    try:
        # Import the dream_queue_digest module from the script's directory
        sys.path.insert(0, _SCRIPT_DIR)
        mod = importlib.import_module("dream_queue_digest")
        dream_path = os.path.realpath(dream_queue_path)
        if not os.path.isfile(dream_path):
            return {"ok": False, "digest": None, "exit_code": 1, "reason": "dream_queue.jsonl not found"}
        result = mod.digest(dream_path)
        return {"ok": True, "digest": result, "exit_code": 0}
    except Exception as exc:
        return {"ok": False, "digest": None, "exit_code": 1, "reason": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Unified read-only stigmergy suite runner"
    )
    parser.add_argument(
        "--dream-queue",
        default=None,
        help="Optional path to dream_queue.jsonl to digest (read-only)",
    )
    args = parser.parse_args()

    validator = run_validator()
    units = run_unittests()
    dream = run_dream_digest(args.dream_queue) if args.dream_queue else {"ok": True, "digest": None, "exit_code": 0}

    # Compact JSON summary on stdout
    summary = {
        "validator_ok": validator["ok"],
        "tests_ran": units["tests_ran"],
        "test_failures": units["test_failures"],
        "dream_digest": dream["digest"] if dream["ok"] else None,
        "exit_code": max(validator["exit_code"], units["exit_code"], dream["exit_code"]),
    }
    # Ensure output is flushed
    print(json.dumps(summary, separators=(",", ":")))
    sys.exit(summary["exit_code"])


if __name__ == "__main__":
    main()