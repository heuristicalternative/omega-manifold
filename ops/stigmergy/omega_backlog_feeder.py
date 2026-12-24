#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

REPO = Path("/home/dante/Documents/OmegaManifold_Local")
OPS = REPO / "ops/stigmergy"
BACKLOG = OPS / "backlog.jsonl"
STATE_PATH = OPS / "backlog_state.json"
QUEUE_DIR = OPS / "queue"
DONE_DIR = OPS / "queue_done"

def main() -> int:
    max_enqueue = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    DONE_DIR.mkdir(parents=True, exist_ok=True)

    # Keep queue bounded: only top up if currently empty
    existing_queue = [p for p in QUEUE_DIR.iterdir() if p.is_file()]
    if existing_queue:
        print(f"QUEUE_BUSY count={len(existing_queue)}")
        return 0

    state = {"enqueued": []}
    if STATE_PATH.exists():
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    seen = set(state.get("enqueued", []))

    # Also treat anything already in queue_done as seen
    for p in DONE_DIR.iterdir():
        if p.is_file():
            for item_id in seen:
                if item_id in p.name:
                    seen.add(item_id)

    items = []
    if BACKLOG.exists():
        for idx, line in enumerate(BACKLOG.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if line:
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError:
                    print(json.dumps({"event": "malformed_backlog_line", "line": idx}), file=sys.stderr)
                    continue
    items.sort(key=lambda x: (int(x.get("priority", 99)), str(x["id"])))

    added = 0
    for item in items:
        item_id = str(item["id"])
        if item_id in seen:
            continue
        kind = item.get("kind", "task")
        ext = ".cmd" if kind == "cmd" else ".task"
        target = QUEUE_DIR / f"{item_id}{ext}"
        target.write_text(str(item["body"]).rstrip() + "\n", encoding="utf-8")
        seen.add(item_id)
        added += 1
        print(f"ENQUEUED {target.name}")
        if added >= max_enqueue:
            break

    state["enqueued"] = sorted(seen)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, STATE_PATH)

    if added == 0:
        print("BACKLOG_EXHAUSTED")
        print(json.dumps({"event": "backlog_exhausted", "exit_code": 0}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
