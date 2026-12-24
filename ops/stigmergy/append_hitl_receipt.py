#!/usr/bin/env python3
"""Append a single HITL receipt line to a JSONL file.

Validates the new line against the required schema
(required keys: id, ts, hitl_actor, head, status, coord_ref, evidence_ref)
and appends it without modifying any existing lines.

Usage:
    python3 ops/stigmergy/append_hitl_receipt.py \
        --file path/to/hitl_backlog.jsonl \
        --id HITL-XXX \
        --actor some_actor \
        --head <hex_hash> \
        --status open|drafted|closed \
        --coord-ref some/coord_ref \
        --evidence-ref path/to/evidence
"""

import argparse
import json
import sys
from datetime import datetime, timezone

REQUIRED_KEYS = {"id", "ts", "hitl_actor", "head", "status", "coord_ref", "evidence_ref"}
ALLOWED_STATUSES = {"open", "drafted", "closed"}


def validate_record(record: dict) -> None:
    """Raise ValueError if the record is missing required keys or has invalid status."""
    missing = REQUIRED_KEYS - set(record.keys())
    if missing:
        raise ValueError(f"missing required keys: {sorted(missing)}")
    if record["status"] not in ALLOWED_STATUSES:
        raise ValueError(
            f"invalid status '{record['status']}'; must be one of {sorted(ALLOWED_STATUSES)}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Append a HITL receipt line to a JSONL file"
    )
    parser.add_argument("--file", required=True, help="Path to the JSONL file")
    parser.add_argument("--id", required=True, help="Receipt ID")
    parser.add_argument("--actor", required=True, help="HITL actor name")
    parser.add_argument("--head", required=True, help="Head hash/identifier")
    parser.add_argument("--status", required=True, help="Status (open|drafted|closed)")
    parser.add_argument("--coord-ref", required=True, help="Coordination reference")
    parser.add_argument("--evidence-ref", required=True, help="Evidence reference path")

    args = parser.parse_args()

    # Build the new record
    new_line = {
        "id": args.id,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hitl_actor": args.actor,
        "head": args.head,
        "status": args.status,
        "coord_ref": args.coord_ref,
        "evidence_ref": args.evidence_ref,
    }

    # Validate the new record
    try:
        validate_record(new_line)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)

    # Append the line (never rewrite prior lines)
    with open(args.file, "a", encoding="utf-8") as f:
        f.write(json.dumps(new_line, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()