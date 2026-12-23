#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.radicle/bin:$HOME/.cargo/bin:$PATH"
REPO="${OMEGA_REPO:-/home/dante/Documents/OmegaManifold_Local}"
BRANCH="${OMEGA_BRANCH:-omega/promo/aimq3496-asm3512-20261221}"
LEDGER="$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
QUEUE_DIR="$REPO/ops/stigmergy/queue"
LOCK_FILE="/tmp/omega_gated_handoff.lock"
DRY_RUN="${1:-}"

exec 9>"$LOCK_FILE"
flock -n 9 || { echo "LOCK_BUSY"; exit 0; }

if find /var/lib/omega/worm -type f ! -perm 0444 -print -quit 2>/dev/null | grep -q .; then
  echo "WORM_BAD"; exit 1
fi

"$REPO/ops/stigmergy/candidates/verify_stigmergy_gate.sh"
WATCH_OUT="$("$REPO/ops/stigmergy/candidates/omega_ai_tick_watch.sh")"
echo "$WATCH_OUT"

Q_COUNT=$(find "$QUEUE_DIR" -maxdepth 1 -type f 2>/dev/null | wc -l || true)
if [ "$Q_COUNT" -gt 0 ] && [ "$DRY_RUN" != "--dry-run" ]; then
  [ -n "${OPENCODE_CMD:-}" ] && bash -lc "$OPENCODE_CMD"
  [ -n "${ANTIGRAVITY_CMD:-}" ] && bash -lc "$ANTIGRAVITY_CMD"
fi

git -C "$REPO" add ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl
HAS_DIFF=0
if ! git -C "$REPO" diff --cached --quiet; then
  HAS_DIFF=1
  if [ "$DRY_RUN" != "--dry-run" ]; then
    LINES=$(wc -l < "$LEDGER")
    git -C "$REPO" commit -m "chore(stigmergy): gated handoff sync (${LINES} lines)"
    # SHEAF_RIEMANN_HOOK
[ -x ops/stigmergy/gates/sheaf_riemann_gate.sh ] && ops/stigmergy/gates/sheaf_riemann_gate.sh
git -C "$REPO" push origin "$BRANCH"
    git -C "$REPO" push rad "$BRANCH"
  fi
fi

HEAD_SHA=$(git -C "$REPO" rev-parse HEAD)
LINES=$(wc -l < "$LEDGER")
printf "{\"head\":\"%s\",\"branch\":\"%s\",\"ledger_lines\":%s,\"queue_items\":%s,\"has_diff\":%s,\"worm\":\"0444_OK\"}\n" "$HEAD_SHA" "$BRANCH" "$LINES" "$Q_COUNT" "$HAS_DIFF" > /tmp/omega_handoff_last.json
cat /tmp/omega_handoff_last.json
