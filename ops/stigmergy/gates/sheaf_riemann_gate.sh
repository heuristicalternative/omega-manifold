#!/usr/bin/env bash
set -euo pipefail
REPO="${REPO:-/home/dante/Documents/OmegaManifold_Local}"
LEDGER="${LEDGER:-$REPO/ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl}"
WORM_DIR="${WORM_DIR:-/var/lib/omega/worm}"
if [ -d "$WORM_DIR" ] && find "$WORM_DIR" -type f ! -perm 0444 -print -quit 2>/dev/null | grep -q .; then
  echo "SHEAF_RIEMANN_FAIL reason=worm_perm" >&2; exit 1
fi
git -C "$REPO" rev-parse --verify HEAD >/dev/null 2>&1 || { echo "SHEAF_RIEMANN_FAIL reason=bad_head" >&2; exit 1; }
[ -s "$LEDGER" ] || { echo "SHEAF_RIEMANN_FAIL reason=empty_ledger" >&2; exit 1; }
python3 - "$LEDGER" <<'PY'
import json, math, sys
path = sys.argv[1]
lines = open(path, encoding="utf-8").read().splitlines()
if not lines:
    raise SystemExit("empty")
for idx, raw in enumerate(lines, 1):
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise SystemExit(f"line {idx} not object")
    for k in ("curvature", "sheaf_residual", "ricci_norm", "holonomy_err"):
        if k in obj and obj[k] is not None:
            v = float(obj[k])
            if not math.isfinite(v) or abs(v) > 1e6:
                raise SystemExit(f"line {idx} invalid {k}={v}")
print(f"SHEAF_RIEMANN_OK lines={len(lines)}")
PY
