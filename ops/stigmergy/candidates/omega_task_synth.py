#!/usr/bin/env python3
"""Proposal-only task synthesizer for the Omega Manifold stigmergy ledger.

Reads the stigmergy checkpoint ledger, tracks consecutive non-zero exit_code
streaks per event/task ID, quarantines any ID whose current streak is >= 2,
and emits at most one bounded proposal to candidates/proposed_tasks.jsonl.

This script never modifies queue/, backlog.jsonl, existing scripts, systemd
units, or /var/lib/omega/worm.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

MAX_PROPOSAL_BYTES = 1024
MAX_PROPOSALS_PER_RUN = 1
QUARANTINE_STREAK = 2

ROOT = Path(os.environ.get("OMEGA_ROOT", Path(__file__).resolve().parents[3]))
LEDGER = ROOT / "ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
PROPOSALS = ROOT / "ops/stigmergy/candidates/proposed_tasks.jsonl"


def extract_task_id(record: dict[str, Any]) -> str | None:
    """Return the event/task identifier from a ledger record, if present."""
    for key in ("task_id", "taskId", "task", "id", "event"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def parse_exit_code(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def scan_ledger(path: Path) -> tuple[dict[str, int], dict[str, dict[str, Any]], list[str]]:
    streaks: dict[str, int] = {}
    last_failure: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    with path.open("r", encoding="utf-8") as handle:
        for lineno, raw in enumerate(handle, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"WARN invalid JSON at line {lineno}: {exc}", file=sys.stderr)
                continue
            if not isinstance(record, dict):
                continue

            task_id = extract_task_id(record)
            if task_id is None:
                continue
            if task_id not in order:
                order.append(task_id)

            if "exit_code" not in record:
                continue
            exit_code = parse_exit_code(record.get("exit_code"))
            if exit_code is None:
                continue

            if exit_code != 0:
                streaks[task_id] = streaks.get(task_id, 0) + 1
                last_failure[task_id] = record
            else:
                streaks[task_id] = 0

    return streaks, last_failure, order


def build_proposal(task_id: str, streak: int, record: dict[str, Any]) -> bytes | None:
    """Serialize one proposal to UTF-8 JSONL within MAX_PROPOSAL_BYTES."""
    payload: dict[str, Any] = {
        "proposal_only": True,
        "task_id": task_id,
        "action": "retry",
        "reason": "consecutive_nonzero_exit_code",
        "streak": streak,
        "source_event": task_id,
    }
    if isinstance(record.get("log_path"), str):
        payload["log_path"] = record["log_path"]
    if isinstance(record.get("runner"), str):
        payload["runner"] = record["runner"]
    if isinstance(record.get("wave"), str):
        payload["wave"] = record["wave"]

    def encode(obj: dict[str, Any]) -> bytes:
        return (
            json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            + b"\n"
        )

    raw = encode(payload)
    if len(raw) <= MAX_PROPOSAL_BYTES:
        return raw

    # Drop optional fields first, then shorten long strings, keeping valid JSON.
    for key in ("log_path", "runner", "wave"):
        payload.pop(key, None)
    raw = encode(payload)
    if len(raw) <= MAX_PROPOSAL_BYTES:
        return raw

    for key in ("source_event", "task_id"):
        value = str(payload[key])
        while value and len(encode({**payload, key: value})) > MAX_PROPOSAL_BYTES:
            value = value[:-1]
        payload[key] = value or "task"
        raw = encode(payload)
        if len(raw) <= MAX_PROPOSAL_BYTES:
            return raw

    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the proposal without writing proposed_tasks.jsonl",
    )
    args = parser.parse_args(argv)

    if not LEDGER.is_file():
        print(f"ERROR missing ledger: {LEDGER}", file=sys.stderr)
        return 1

    streaks, last_failure, order = scan_ledger(LEDGER)

    quarantined = {
        task_id for task_id in order if streaks.get(task_id, 0) >= QUARANTINE_STREAK
    }
    for task_id in order:
        if task_id in quarantined:
            print(f"QUARANTINE:{task_id}")

    # Prefer the most recent non-quarantined task with a non-zero exit streak.
    candidates: list[str] = []
    for task_id in reversed(order):
        if task_id in quarantined:
            continue
        if task_id in last_failure and streaks.get(task_id, 0) > 0:
            candidates.append(task_id)

    if not candidates:
        print("NO_PROPOSAL")
        return 0

    proposals_written = 0
    for task_id in candidates:
        if proposals_written >= MAX_PROPOSALS_PER_RUN:
            break
        raw = build_proposal(task_id, streaks[task_id], last_failure[task_id])
        if raw is None:
            print(f"SKIP oversized proposal for {task_id}", file=sys.stderr)
            continue
        if len(raw) > MAX_PROPOSAL_BYTES:
            print(f"SKIP proposal exceeds {MAX_PROPOSAL_BYTES} bytes", file=sys.stderr)
            continue

        if args.dry_run:
            print(f"DRY_RUN would append {len(raw)} bytes to {PROPOSALS}")
            sys.stdout.write(raw.decode("utf-8"))
        else:
            PROPOSALS.parent.mkdir(parents=True, exist_ok=True)
            with PROPOSALS.open("ab") as handle:
                handle.write(raw)
            print(f"PROPOSED:{task_id} bytes={len(raw)}")
        proposals_written += 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
