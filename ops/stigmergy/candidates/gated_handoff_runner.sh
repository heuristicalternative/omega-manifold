#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.radicle/bin:$HOME/.cargo/bin:$PATH"
REPO="${OMEGA_REPO:-/home/dante/Documents/OmegaManifold_Local}"
BRANCH="${OMEGA_BRANCH:-main}"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
QUEUE_DIR="$REPO/ops/stigmergy/queue"
LOCK_FILE="/tmp/omega_gated_handoff.lock"
GATE="$REPO/ops/stigmergy/gates/sheaf_riemann_gate.sh"
WORM_DIR="${WORM_DIR:-/var/lib/omega/worm}"
DRY_RUN="${1:-}"

# OMEGA_RULES: always run omega-spore first; it is read-only.
if command -v omega-spore >/dev/null 2>&1; then
  omega-spore || true
fi

exec 9>"$LOCK_FILE"
flock -n 9 || { echo "LOCK_BUSY"; exit 0; }

if find "$WORM_DIR" -type f ! -perm 0444 -print -quit 2>/dev/null | grep -q .; then
  echo "WORM_BAD"; exit 1
fi

"$REPO/ops/stigmergy/candidates/verify_stigmergy_gate.sh"
WATCH_OUT="$(OMEGA_BRANCH="$BRANCH" "$REPO/ops/stigmergy/candidates/omega_ai_tick_watch.sh" || true)"
echo "$WATCH_OUT"

Q_COUNT=$(find "$QUEUE_DIR" -maxdepth 1 -type f 2>/dev/null | wc -l || true)
if [ "$Q_COUNT" -gt 0 ] && [ "$DRY_RUN" != "--dry-run" ]; then
  [ -n "${OPENCODE_CMD:-}" ] && bash -lc "$OPENCODE_CMD"
  [ -n "${ANTIGRAVITY_CMD:-}" ] && bash -lc "$ANTIGRAVITY_CMD"
fi

HAS_DIFF=0
if ! git -C "$REPO" diff --quiet -- ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl; then
  HAS_DIFF=1
  if [ "$DRY_RUN" != "--dry-run" ] && [ "$BRANCH" != "main" ]; then
    [ -x "$GATE" ] && "$GATE"
    git -C "$REPO" add ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl
    LINES=$(wc -l < "$LEDGER")
    git -C "$REPO" commit -m "chore(stigmergy): gated handoff sync (${LINES} lines)"
    git -C "$REPO" push origin "$BRANCH"
    git -C "$REPO" push rad "$BRANCH"
  fi
fi

HEAD_SHA=$(git -C "$REPO" rev-parse HEAD)
LINES=$(wc -l < "$LEDGER")
RECORD=$(printf '{"event":"gated_handoff","timestamp_utc":"%s","head":"%s","branch":"%s","ledger_lines":%s,"queue_items":%s,"has_diff":%s,"worm":"0444_OK"}' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$HEAD_SHA" "$BRANCH" "$LINES" "$Q_COUNT" "$HAS_DIFF")
printf '%s\n' "$RECORD" > /tmp/omega_handoff_last.json
if [ "$DRY_RUN" != "--dry-run" ]; then
  # OMEGA_RULES: record state changes as 1-line JSONL appends in the ledger.
  printf '%s\n' "$RECORD" >> "$LEDGER"
fi
cat /tmp/omega_handoff_last.json
