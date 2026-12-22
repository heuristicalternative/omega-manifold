#!/usr/bin/env bash
set -euo pipefail
MODE="${OMEGA_SHEAF_GATE_MODE:-off}"
LEDGER="/home/dante/Documents/OmegaManifold_Local/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
if [ "$MODE" != "enforce" ]; then
  echo "SHEAF_RIEMANN_GATE=DORMANT mode=$MODE"
  exit 0
fi
find /var/lib/omega/worm -type f ! -perm 0444 -print -quit 2>/dev/null | grep -q . && { echo "SHEAF_RIEMANN_GATE=FAIL worm"; exit 1; }
[ -s "$LEDGER" ] || { echo "SHEAF_RIEMANN_GATE=FAIL ledger"; exit 1; }
echo "SHEAF_RIEMANN_GATE=PASS_BASIC mode=$MODE"
