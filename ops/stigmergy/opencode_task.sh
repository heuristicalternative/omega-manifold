#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 \"<task prompt>\" [event_name] [primary_model] [timeout_s]" >&2
  exit 2
fi

TASK_PROMPT="$1"
EVENT_NAME="${2:-opencode_task_run}"
PRIMARY_MODEL="${3:-ollama/qwen2.5-coder:7b-16k}"
TIMEOUT_S="${4:-${OPENCODE_TIMEOUT_S:-75}}"

REPO="/home/dante/Documents/OmegaManifold_Local"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
FLOCK_WRAP="$REPO/ops/stigmergy/wgsl_bench_flock.sh"
LOG_DIR="/tmp/opencode_runs"
mkdir -p "$LOG_DIR"

TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RUN_LOG="$LOG_DIR/${TS//[:]/-}_${EVENT_NAME}.log"
PROMPT_BYTES="$(printf '%s' "$TASK_PROMPT" | wc -c | tr -d ' ')"

# Ordered local-first + free-tier fallback chain
MODELS=("$PRIMARY_MODEL")
for m in \
  "opencode/deepseek-v4.1-flash-free" \
  "opencode/mimo-v2.6-flash-free" \
  "opencode/nemotron-3.5-lightning-free"; do
  [[ "$m" != "$PRIMARY_MODEL" ]] && MODELS+=("$m")
done

START_S="$(date +%s)"
RC=1
USED_MODEL="$PRIMARY_MODEL"
RUNNER="opencode_cli"
ATTEMPTS=0

for MODEL in "${MODELS[@]}"; do
  ATTEMPTS=$((ATTEMPTS + 1))
  USED_MODEL="$MODEL"
  : > "$RUN_LOG"
  CMD=(/home/dante/.opencode/bin/opencode run -m "$MODEL" "$TASK_PROMPT")
  if [[ "$MODEL" == ollama/* && -x "$FLOCK_WRAP" ]]; then
    CMD=("$FLOCK_WRAP" "${CMD[@]}")
  fi

  timeout -k 5 "$TIMEOUT_S" "${CMD[@]}" </dev/null >"$RUN_LOG" 2>&1 &
  RUN_PID=$!
  while kill -0 "$RUN_PID" 2>/dev/null; do
    ELAPSED="$(( $(date +%s) - START_S ))"
    echo "[opencode_task] running event=$EVENT_NAME model=$MODEL attempt=$ATTEMPTS elapsed=${ELAPSED}s/${TIMEOUT_S}s" >&2
    sleep 10
  done

  set +e
  wait "$RUN_PID"
  RC=$?
  set -e

  if [[ "$RC" -eq 0 && -s "$RUN_LOG" ]]; then
    if ! grep -qiE "429|rate.?limit|quota|exceeded" "$RUN_LOG"; then
      RUNNER="opencode_cli"
      break
    fi
  fi
  echo "[opencode_task] model=$MODEL failed/empty/rate-limited (rc=$RC); trying next" >&2
done

# Final fallback: direct local Ollama /v1/chat/completions
if [[ "$RC" -ne 0 || ! -s "$RUN_LOG" ]]; then
  RUNNER="ollama_v1_fallback"
  USED_MODEL="ollama/qwen2.5-coder:7b-16k"
  ATTEMPTS=$((ATTEMPTS + 1))
  set +e
  python3 - "qwen2.5-coder:7b-16k" "$TASK_PROMPT" "$RUN_LOG" <<'PY'
import json, sys, urllib.request
model, prompt, log_path = sys.argv[1:]
payload = json.dumps({
    "model": model,
    "messages": [
        {"role": "system", "content": "Follow OMEGA_RULES.md strictly. Never mutate /var/lib/omega/worm (READ_ONLY_0444). Be concise."},
        {"role": "user", "content": prompt},
    ],
    "max_tokens": 512,
}).encode("utf-8")
req = urllib.request.Request(
    "http://127.0.0.1:11434/v1/chat/completions",
    data=payload,
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=60) as resp:
    data = json.loads(resp.read().decode("utf-8"))
text = data["choices"][0]["message"]["content"].strip()
with open(log_path, "w", encoding="utf-8") as f:
    f.write(text + "\n")
print(text)
PY
  RC=$?
  set -e
fi

END_S="$(date +%s)"
DUR_S="$((END_S - START_S))"
OUT_BYTES="$(wc -c < "$RUN_LOG" 2>/dev/null | tr -d ' ' || echo 0)"

python3 - "$LEDGER" "$TS" "$EVENT_NAME" "$USED_MODEL" "$RUNNER" "$RC" "$DUR_S" "$TIMEOUT_S" "$ATTEMPTS" "$PROMPT_BYTES" "$OUT_BYTES" "$RUN_LOG" <<'PY'
import json, sys
ledger, ts, event, model, runner, rc, dur_s, timeout_s, attempts, pbytes, obytes, log_path = sys.argv[1:]
entry = {
    "checkpoint_id": "CHK-3BP-PSPACE-220",
    "wave": "S2_V71_CANDIDATE",
    "timestamp_utc": ts,
    "event": event,
    "model": model,
    "runner": runner,
    "attempts": int(attempts),
    "prompt_bytes": int(pbytes),
    "output_bytes": int(obytes),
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
