#!/usr/bin/env python3
import json, sys
REQ = ("id", "parent_id", "depth", "coord_hex", "role", "target_paths", "verify_cmd", "dedup_hash", "max_attempts", "attempts", "status", "bd4_state")
VALID_STATUS = {"QUEUED", "RUNNING", "DONE_VERIFIED", "FAILED", "QUARANTINE"}
VALID_BD4 = {"TRUE", "FALSE", "BOTH", "NEITHER"}
path = sys.argv[1]
rows = [json.loads(l) for i, l in enumerate(open(path, encoding="utf-8"), 1) if l.strip()]
errors = []
for idx, r in enumerate(rows, 1):
    rid = r.get("id")
    missing = [k for k in REQ if k not in r]
    if missing:
        errors.append(f"line {idx} ({rid}): missing {missing}")
    if r.get("status") not in VALID_STATUS:
        errors.append(f"line {idx} ({rid}): bad status {r.get('status')}")
    if r.get("bd4_state") not in VALID_BD4:
        errors.append(f"line {idx} ({rid}): bad bd4_state {r.get('bd4_state')}")
    dh = r.get("dedup_hash")
    if not isinstance(dh, str) or len(dh) < 8:
        errors.append(f"line {idx} ({rid}): invalid dedup_hash")
if errors:
    print("SCHEMA_V2_FAIL", *errors, sep="\n"); sys.exit(1)
print(f"SCHEMA_V2_OK rows={len(rows)}")
# ag-scope-check
