#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 \"<task prompt>\" [event_name] [model] [timeout_s]" >&2
  exit 2
fi

TASK_PROMPT="$1"
EVENT_NAME="${2:-opencode_task_run}"
MODEL="${3:-ollama/qwen2.5-coder:7b-16k}"
TIMEOUT_S="${4:-${OPENCODE_TIMEOUT_S:-120}}"

REPO="/home/dante/Documents/OmegaManifold_Local"
RULES="$REPO/OMEGA_RULES.md"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
FLOCK_WRAP="$REPO/ops/stigmergy/wgsl_bench_flock.sh"
LOG_DIR="/tmp/opencode_runs"
mkdir -p "$LOG_DIR"

TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RUN_LOG="$LOG_DIR/${TS//[:]/-}_${EVENT_NAME}.log"

FULL_PROMPT="$TASK_PROMPT"
if [[ -f "$RULES" ]]; then
  FULL_PROMPT="$(printf "Follow OMEGA_RULES.md strictly (no /var/lib/omega/worm mutations):\n\n%s\n\nTask:\n%s" "$(cat "$RULES")" "$TASK_PROMPT")"
fi

START_S="$(date +%s)"
CMD=(/home/dante/.opencode/bin/opencode run -m "$MODEL" "$FULL_PROMPT")
if [[ -x "$FLOCK_WRAP" ]]; then
  CMD=("$FLOCK_WRAP" "${CMD[@]}")
fi

# Run with closed stdin and hard timeout in background, emitting heartbeat to stderr
timeout -k 5 "$TIMEOUT_S" "${CMD[@]}" </dev/null >"$RUN_LOG" 2>&1 &
RUN_PID=$!

while kill -0 "$RUN_PID" 2>/dev/null; do
  ELAPSED="$(( $(date +%s) - START_S ))"
  echo "[opencode_task] running event=$EVENT_NAME elapsed=${ELAPSED}s/${TIMEOUT_S}s pid=$RUN_PID" >&2
  sleep 10
done

set +e
wait "$RUN_PID"
RC=$?
set -e
END_S="$(date +%s)"
DUR_S="$((END_S - START_S))"

python3 - "$LEDGER" "$TS" "$EVENT_NAME" "$MODEL" "$RC" "$DUR_S" "$TIMEOUT_S" "$RUN_LOG" <<'PY'
import json, sys
ledger, ts, event, model, rc, dur_s, timeout_s, log_path = sys.argv[1:]
entry = {
    "checkpoint_id": "CHK-3BP-PSPACE-220",
    "wave": "S2_V71_CANDIDATE",
    "timestamp_utc": ts,
    "event": event,
    "model": model,
    "exit_code": int(rc),
    "duration_s": int(dur_s),
    "timeout_s": int(timeout_s),
    "log_path": log_path,
    "baseline_mutation": False,
}
with open(ledger, "a", encoding="utf-8") as f:
    f.write(json.dumps(entry, separators=(",", ":")) + "\n")
print(json.dumps(entry, separators=(",", ":")))
PY
exit "$RC"
