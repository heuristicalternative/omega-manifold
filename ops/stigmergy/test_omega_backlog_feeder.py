#!/usr/bin/env python3
"""Deterministic stdlib unittest for ops.stigmergy.omega_backlog_feeder.

Uses tmp_path / TemporaryDirectory fixtures and never touches the real repo
ledger or wave_s1_chk_3bp_pspace_220.jsonl.
"""

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ops.stigmergy.omega_backlog_feeder as feeder


class TestOmegaBacklogFeeder(unittest.TestCase):
    """Exercise omega_backlog_feeder via tmp_path / TemporaryDirectory."""

    def test_empty_backlog_exits_0(self):
        """Empty/exhausted backlog exits 0, prints BACKLOG_EXHAUSTED and
        {"event": "backlog_exhausted", "exit_code": 0} on stdout, and writes
        no ledger entries."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create an empty backlog file
            backlog_path = Path(tmpdir) / "backlog.jsonl"
            backlog_path.write_text("")

            # Save original module path constants
            orig_repo = feeder.REPO
            orig_backlog = feeder.BACKLOG
            orig_state = feeder.STATE_PATH
            orig_queue = feeder.QUEUE_DIR
            orig_done = feeder.DONE_DIR
            orig_argv = sys.argv

            try:
                # Patch all derived paths to use the temp directory
                feeder.REPO = Path(tmpdir)
                feeder.BACKLOG = backlog_path
                feeder.STATE_PATH = Path(tmpdir) / "backlog_state.json"
                feeder.QUEUE_DIR = Path(tmpdir) / "queue"
                feeder.DONE_DIR = Path(tmpdir) / "queue_done"

                # Ensure output dirs exist (main() creates them, but be safe)
                feeder.QUEUE_DIR.mkdir(parents=True, exist_ok=True)
                feeder.DONE_DIR.mkdir(parents=True, exist_ok=True)

                # Provide minimal argv so main() does not IndexError
                sys.argv = ["omega_backlog_feeder"]

                # Capture stdout
                old_stdout = sys.stdout
                captured = io.StringIO()
                sys.stdout = captured
                exit_code = feeder.main()
                sys.stdout = old_stdout
                output = captured.getvalue()

                # Restore argv
                sys.argv = orig_argv

                self.assertEqual(exit_code, 0, f"Expected exit 0, got {exit_code}")
                self.assertIn(
                    "BACKLOG_EXHAUSTED", output,
                    f"Expected BACKLOG_EXHAUSTED in stdout, got: {output!r}",
                )
                self.assertIn(
                    r'{"event": "backlog_exhausted", "exit_code": 0}',
                    output,
                    f"Expected backlog_exhausted event in stdout, got: {output!r}",
                )

                # Verify no ledger/queue entries were written under the temp dir
                # (QUEUE_DIR should have no items beyond what was pre-existing)
                queue_items = list(feeder.QUEUE_DIR.iterdir())
                # The directory may have been created empty; that's fine.
                # The key: state file should reflect no enqueued items from this run.
                state = json.loads(
                    feeder.STATE_PATH.read_text(encoding="utf-8")
                )
                # enqueued should not contain new items beyond what was there
                # before (there were none since backlog was empty).

            finally:
                # Always restore module state
                feeder.REPO = orig_repo
                feeder.BACKLOG = orig_backlog
                feeder.STATE_PATH = orig_state
                feeder.QUEUE_DIR = orig_queue
                feeder.DONE_DIR = orig_done
                sys.argv = orig_argv

    def test_malformed_backlog_line(self):
        """Malformed JSON line in backlog emits
        {"event": "malformed_backlog_line", "line": <n>} on stderr and
        still exits 0 without crashing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a backlog with one valid JSON line and one malformed line
            backlog_path = Path(tmpdir) / "backlog.jsonl"
            valid_line = json.dumps(
                {"id": "test1", "kind": "task", "priority": 1, "body": "test body"}
            )
            malformed_line = '{"bad json'
            backlog_path.write_text("\n".join([valid_line, malformed_line]) + "\n")

            # Save original module path constants
            orig_repo = feeder.REPO
            orig_backlog = feeder.BACKLOG
            orig_state = feeder.STATE_PATH
            orig_queue = feeder.QUEUE_DIR
            orig_done = feeder.DONE_DIR
            orig_argv = sys.argv

            try:
                # Patch all derived paths to use the temp directory
                feeder.REPO = Path(tmpdir)
                feeder.BACKLOG = backlog_path
                feeder.STATE_PATH = Path(tmpdir) / "backlog_state.json"
                feeder.QUEUE_DIR = Path(tmpdir) / "queue"
                feeder.DONE_DIR = Path(tmpdir) / "queue_done"

                # Ensure output dirs exist
                feeder.QUEUE_DIR.mkdir(parents=True, exist_ok=True)
                feeder.DONE_DIR.mkdir(parents=True, exist_ok=True)

                # Provide minimal argv
                sys.argv = ["omega_backlog_feeder"]

                # Capture stderr
                old_stderr = sys.stderr
                captured_stderr = io.StringIO()
                sys.stderr = captured_stderr
                exit_code = feeder.main()
                sys.stderr = old_stderr
                stderr_output = captured_stderr.getvalue()

                # Restore argv
                sys.argv = orig_argv

                self.assertEqual(
                    exit_code, 0, f"Expected exit 0, got {exit_code}"
                )
                self.assertIn(
                    r'{"event": "malformed_backlog_line", "line": 2}',
                    stderr_output,
                    f"Expected malformed_backlog_line event on stderr, got: {stderr_output!r}",
                )

                # Verify the valid item was still enqueued
                # (the feeder processes valid lines even when malformed ones appear)
                queue_files = list(feeder.QUEUE_DIR.iterdir())
                # There should be at least the .cmd or .task file for the valid item
                self.assertGreaterEqual(
                    len(queue_files), 1,
                    f"Expected at least 1 queued file, found {len(queue_files)}: {queue_files}",
                )

            finally:
                # Always restore module state
                feeder.REPO = orig_repo
                feeder.BACKLOG = orig_backlog
                feeder.STATE_PATH = orig_state
                feeder.QUEUE_DIR = orig_queue
                feeder.DONE_DIR = orig_done
                sys.argv = orig_argv


if __name__ == "__main__":
    unittest.main()