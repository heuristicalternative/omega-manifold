#!/usr/bin/env bash
set -euo pipefail

REPO="/home/dante/Documents/OmegaManifold_Local"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
QUEUE_DIR="$REPO/ops/stigmergy/queue"
DONE_DIR="$REPO/ops/stigmergy/queue_done"
OPENCODE_TASK="$REPO/ops/stigmergy/opencode_task.sh"

mkdir -p "$QUEUE_DIR" "$DONE_DIR"
TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Read highest available CPU/APU temp in Celsius (fallback 0 if unreadable)
TEMP_C="$(python3 - <<'PY'
import glob
temps = []
for p in glob.glob("/sys/class/thermal/thermal_zone*/temp") + glob.glob("/sys/class/hwmon/hwmon*/temp*_input"):
    try:
        v = int(open(p).read().strip())
        if v > 1000:
            v //= 1000
        if 0 < v < 150:
            temps.append(v)
    except Exception:
        pass
print(max(temps) if temps else 0)
PY
)"

log_spore() {
  local event="$1" mode="$2" detail="$3"
  python3 - "$LEDGER" "$TS" "$event" "$mode" "$TEMP_C" "$detail" <<'PY'
import json, sys
ledger, ts, event, mode, temp_c, detail = sys.argv[1:]
entry = {
    "checkpoint_id": "CHK-3BP-PSPACE-220",
    "wave": "S2_V71_CANDIDATE",
    "timestamp_utc": ts,
    "event": event,
    "mode": mode,
    "temp_c": int(temp_c),
    "detail": detail,
    "baseline_mutation": False,
}
with open(ledger, "a", encoding="utf-8") as f:
    f.write(json.dumps(entry, separators=(",", ":")) + "\n")
print(json.dumps(entry, separators=(",", ":")))
PY
}

# 1. Thermal rest gate (>= 82 C)
if [[ "$TEMP_C" -ge 82 ]]; then
  log_spore "thermal_pause" "rest" "apu_temp_ge_82c_skipping_tick"
  exit 0
fi

# 2. Pick oldest queued task (if any)
NEXT_TASK="$(find "$QUEUE_DIR" -maxdepth 1 -type f -name '*.task' | sort | head -n 1 || true)"

if [[ -n "$NEXT_TASK" && "$TEMP_C" -lt 75 ]]; then
  TASK_NAME="$(basename "$NEXT_TASK" .task)"
  TASK_PROMPT="$(cat "$NEXT_TASK")"
  mv "$NEXT_TASK" "$DONE_DIR/${TS//[:]/-}_${TASK_NAME}.task"
  nice -n 15 ionice -c 3 "$OPENCODE_TASK" "$TASK_PROMPT" "queue_${TASK_NAME}" ollama/qwen2.5-coder:7b-16k 90 || true
  exit 0
fi

# 3. Dream / consolidation mode (idle queue or warm 75-81 C)
JSONL_COUNT="$(python3 - "$LEDGER" <<'PY'
import json, sys
lines = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
for l in lines:
    json.loads(l)
print(len(lines))
PY
)"
find /tmp/opencode_runs -type f -name '*.log' -mtime +7 -delete 2>/dev/null || true
MODE="dream_idle"
[[ "$TEMP_C" -ge 75 ]] && MODE="dream_warm"
log_spore "dream_consolidation_ok" "$MODE" "jsonl_valid_lines=${JSONL_COUNT}"
