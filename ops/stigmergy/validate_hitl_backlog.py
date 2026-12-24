#!/usr/bin/env python3
"""Validate a JSONL file containing HITL backlog entries.

Each non-empty line must be valid JSON containing the required keys:
	id, ts, hitl_actor, head, status, coord_ref, evidence_ref.

Exits 0 if all lines pass, non-zero with line number and missing keys otherwise.
Uses only Python stdlib.
"""

import sys
import json

REQUIRED_KEYS = {"id", "ts", "hitl_actor", "head", "status", "coord_ref", "evidence_ref"}


def validate(path: str) -> int:
    errors = 0
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                print(f"line {line_no}: invalid JSON: {exc}", file=sys.stderr)
                errors += 1
                continue
            missing = REQUIRED_KEYS - set(record.keys())
            if missing:
                print(
                    f"line {line_no}: missing keys {sorted(missing)}",
                    file=sys.stderr,
                )
                errors += 1
    if errors:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path-to-jsonl>", file=sys.stderr)
        sys.exit(2)
    validate(sys.argv[1])