#!/usr/bin/env python3
"""Stdlib unit tests for validate_hitl_backlog.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest


class TestValidateHitlBacklog(unittest.TestCase):
    """Unit tests for the JSONL validator using tempfile isolation."""

    def run_validator(self, lines: list[str]) -> subprocess.CompletedProcess:
        """Write `lines` as JSONL and run the validator, returning the CompletedProcess."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "hitl_backlog.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            validator = os.path.join(
                "/home/dante/Documents/OmegaManifold_Worktrees/oc-validator", "ops", "stigmergy", "validate_hitl_backlog.py"
            )
            return subprocess.run(
                [sys.executable, validator, "hitl_backlog.jsonl"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
            )

    def test_valid_jsonl_lines(self) -> None:
        """Valid lines should exit 0."""
        lines = [
            json.dumps({
                "id": "HITL-001",
                "ts": "2026-12-24T09:54:00Z",
                "hitl_actor": "dante-gabryell",
                "head": "abc123",
                "status": "open",
                "coord_ref": "oc/memento-adapter",
                "evidence_ref": "ops/stigmergy/test.py",
            }),
            json.dumps({
                "id": "HITL-002",
                "ts": "2026-12-24T10:02:29Z",
                "hitl_actor": "opencode",
                "head": "def456",
                "status": "drafted",
                "coord_ref": "oc/next",
                "evidence_ref": "ops/stigmergy/inspection.py",
            }),
        ]
        result = self.run_validator(lines)
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")

    def test_malformed_json_line(self) -> None:
        """A malformed JSON line should cause exit non-zero."""
        lines = [
            json.dumps({"id": "HITL-001", "ts": "2026-12-24T09:54:00Z", "hitl_actor": "dante",
                        "head": "abc123", "status": "open", "coord_ref": "oc/mem", "evidence_ref": "ops/stigmergy/test.py"}),
            "this is not json at all",
            json.dumps({"id": "HITL-003", "ts": "2026-12-24T11:00:00Z", "hitl_actor": "test",
                        "head": "ghi789", "status": "closed", "coord_ref": "oc/test", "evidence_ref": "ops/stigmergy/test.py"}),
        ]
        result = self.run_validator(lines)
        self.assertNotEqual(result.returncode, 0, "malformed JSON should fail validation")

    def test_missing_required_field(self) -> None:
        """A line missing a required key should cause exit non-zero."""
        lines = [
            json.dumps({
                "id": "HITL-001",
                "ts": "2026-12-24T09:54:00Z",
                "hitl_actor": "dante-gabryell",
                "head": "abc123",
                # missing: status, coord_ref, evidence_ref
            }),
        ]
        result = self.run_validator(lines)
        self.assertNotEqual(result.returncode, 0, "missing required keys should fail validation")

    def test_empty_lines_skipped(self) -> None:
        """Empty lines should be skipped without error."""
        lines = [
            json.dumps({
                "id": "HITL-001",
                "ts": "2026-12-24T09:54:00Z",
                "hitl_actor": "dante-gabryell",
                "head": "abc123",
                "status": "open",
                "coord_ref": "oc/mem",
                "evidence_ref": "ops/stigmergy/test.py",
            }),
            "",
            json.dumps({
                "id": "HITL-002",
                "ts": "2026-12-24T10:02:29Z",
                "hitl_actor": "opencode",
                "head": "def456",
                "status": "drafted",
                "coord_ref": "oc/next",
                "evidence_ref": "ops/stigmergy/inspection.py",
            }),
        ]
        result = self.run_validator(lines)
        self.assertEqual(result.returncode, 0, f"empty lines should pass: stderr={result.stderr}")


if __name__ == "__main__":
    unittest.main()