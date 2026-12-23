#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.radicle/bin:$HOME/.cargo/bin:$PATH"
REPO="${OMEGA_REPO:-/home/dante/Documents/OmegaManifold_Local}"
BRANCH="${OMEGA_BRANCH:-main}"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
QUEUE_DIR="$REPO/ops/stigmergy/queue"
OUT_JSON="/tmp/omega_ai_tick_watch.json"
BAD_WORM="$(find /var/lib/omega/worm -type f ! -perm 0444 -print -quit 2>/dev/null || true)"
LOCAL_H="$(git -C "$REPO" rev-parse HEAD)"
ORIGIN_H="$(git -C "$REPO" ls-remote origin "refs/heads/$BRANCH" 2>/dev/null | awk '{print $1}' || true)"
RAD_H="$(git -C "$REPO" rev-parse "refs/remotes/rad/$BRANCH" 2>/dev/null || true)"
QUEUE_ITEMS="$(ls -A "$QUEUE_DIR" 2>/dev/null | tr '\n' ',' || true)"
PARITY_OK=0; [[ -n "$LOCAL_H" && "$LOCAL_H" == "$ORIGIN_H" && "$LOCAL_H" == "$RAD_H" ]] && PARITY_OK=1
WORM_OK=0; [[ -z "$BAD_WORM" ]] && WORM_OK=1
METRICS="$(python3 -c 'import json,sys; p=sys.argv[1]; lines=[json.loads(x) for x in open(p,encoding="utf-8") if x.strip()]; print(len(lines), lines[-1].get("event",""))' "$LEDGER")"
LINES="${METRICS%% *}"; LAST_EVENT="${METRICS#* }"
cat > "$OUT_JSON" <<JSON
{"worm_0444_ok":$WORM_OK,"parity_ok":$PARITY_OK,"head":"$LOCAL_H","ledger_lines":$LINES,"last_event":"$LAST_EVENT","queue":"$QUEUE_ITEMS"}
JSON
if [[ "$WORM_OK" -ne 1 || "$PARITY_OK" -ne 1 ]]; then
  echo "DRIFT_ALERT worm_ok=$WORM_OK parity_ok=$PARITY_OK head=$LOCAL_H" >&2
  exit 1
fi
echo "WATCH_OK lines=$LINES event=$LAST_EVENT head=${LOCAL_H:0:7} queue=${QUEUE_ITEMS:-empty}"
