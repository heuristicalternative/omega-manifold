#!/usr/bin/env python3
"""Stdlib unit tests for append_hitl_receipt.py using tempfile.TemporaryDirectory."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


# Path to the appender script (this worktree), resolved relative to this test file
_APPEND_SCRIPT = Path(__file__).resolve().parent / "append_hitl_receipt.py"


class TestAppendHitlReceipt(unittest.TestCase):
    """Unit tests for the HITL receipt appender."""

    def run_appender(self, file_path: str, **kwargs) -> subprocess.CompletedProcess:
        """Run the appender with the given file and kwargs, return CompletedProcess."""
        cmd = [
            sys.executable,
            _APPEND_SCRIPT,
            "--file", file_path,
            "--id", kwargs.pop("id", "test-id"),
            "--actor", kwargs.pop("actor", "test-actor"),
            "--head", kwargs.pop("head", "abc123"),
            "--status", kwargs.pop("status", "open"),
            "--coord-ref", kwargs.pop("coord_ref", "oc/test"),
            "--evidence-ref", kwargs.pop("evidence_ref", "ops/test.py"),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(file_path))
        return result

    def test_valid_append_preserving_existing_lines(self) -> None:
        """A valid append should add one line without removing existing lines."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "hitl_backlog.jsonl")
            # Initialize with two existing lines
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(json.dumps({
                    "id": "HITL-001",
                    "ts": "2026-12-24T09:54:00Z",
                    "hitl_actor": "dante-gabryell",
                    "head": "22d60359b2092a43963568e55efd19b48f829c5b",
                    "status": "open",
                    "coord_ref": "oc/memento-adapter",
                    "evidence_ref": "ops/stigmergy/test.py",
                }) + "\n")
                f.write(json.dumps({
                    "id": "HITL-002",
                    "ts": "2026-12-24T10:02:29Z",
                    "hitl_actor": "opencode",
                    "head": "58c2c6b2a59864326f6f611e69d9a5e09b398fce",
                    "status": "drafted",
                    "coord_ref": "oc/next",
                    "evidence_ref": "ops/stigmergy/inspection.py",
                }) + "\n")

            # Append a new line
            result = self.run_appender(file_path, id="HITL-003", actor="new-actor",
                                       head="def456", status="closed",
                                       coord_ref="oc/new", evidence_ref="ops/new.py")
            self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")

            # Read back and verify all three lines present
            with open(file_path, "r", encoding="utf-8") as f:
                lines = [json.loads(l) for l in f if l.strip()]

            self.assertEqual(len(lines), 3, f"expected 3 lines, got {len(lines)}")
            ids = [l["id"] for l in lines]
            self.assertIn("HITL-001", ids)
            self.assertIn("HITL-002", ids)
            self.assertIn("HITL-003", ids)

    def test_invalid_status_rejected(self) -> None:
        """An invalid status should cause non-zero exit."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "hitl_backlog.jsonl")
            # First append a valid line so the file exists
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(json.dumps({
                    "id": "HITL-001",
                    "ts": "2026-12-24T09:54:00Z",
                    "hitl_actor": "dante-gabryell",
                    "head": "22d60359b2092a43963568e55efd19b48f829c5b",
                    "status": "open",
                    "coord_ref": "oc/mem",
                    "evidence_ref": "ops/test.py",
                }) + "\n")
            # Now try invalid status
            result = self.run_appender(file_path, id="HITL-002", actor="x",
                                       head="abc", status="invalid_status",
                                       coord_ref="oc/test", evidence_ref="ops/test.py")
            self.assertNotEqual(result.returncode, 0, "invalid status should fail")

    def test_missing_arg_rejected(self) -> None:
        """Missing required CLI arg should cause non-zero exit."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "hitl_backlog.jsonl")
            cmd = [
                sys.executable,
                _APPEND_SCRIPT,
                "--file", file_path,
                "--id", "HITL-003",
                # missing --actor
                "--head", "abc",
                "--status", "open",
                "--coord-ref", "oc/test",
                "--evidence-ref", "ops/test.py",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=tmpdir)
            self.assertNotEqual(result.returncode, 0, "missing --actor should fail")