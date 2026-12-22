#!/usr/bin/env bash
# Proposal-only gate: syntax-check stigmergy scripts, validate the ledger,
# confirm the worm tree stays readable/READ_ONLY_0444, and check the diff.
set -euo pipefail

OMEGA_ROOT="${OMEGA_ROOT:-/home/dante/Documents/OmegaManifold_Local}"
WORM_ROOT="${WORM_ROOT:-/var/lib/omega/worm}"
LEDGER="ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"

fail() {
  echo "GATE_FAIL: $*" >&2
  exit 1
}

cd "$OMEGA_ROOT" || fail "cannot cd to $OMEGA_ROOT"

shopt -s nullglob
sh_files=(ops/stigmergy/*.sh)
py_files=(ops/stigmergy/*.py)
shopt -u nullglob

for f in "${sh_files[@]}"; do
  bash -n "$f" || fail "bash syntax check failed: $f"
done

if ((${#py_files[@]} > 0)); then
  python3 -m py_compile "${py_files[@]}" || fail "python compile check failed"
fi

[ -f "$LEDGER" ] || fail "missing ledger: $LEDGER"
python3 - "$LEDGER" <<'PY' || fail "ledger JSON validation failed"
import json
import sys

path = sys.argv[1]
with open(path, encoding="utf-8") as handle:
    for lineno, raw in enumerate(handle, 1):
        line = raw.strip()
        if not line:
            continue
        try:
            json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"invalid JSON at {path}:{lineno}: {exc}", file=sys.stderr)
            sys.exit(1)
PY

[ -d "$WORM_ROOT" ] || fail "worm root missing: $WORM_ROOT"
[ -r "$WORM_ROOT" ] || fail "worm root not readable: $WORM_ROOT"
[ -x "$WORM_ROOT" ] || fail "worm root not traversable: $WORM_ROOT"

bad_readable="$(find "$WORM_ROOT" -type f ! -readable -print -quit)" \
  || fail "cannot scan worm root: $WORM_ROOT"
[ -z "$bad_readable" ] || fail "worm file not readable: $bad_readable"

bad_mode="$(find "$WORM_ROOT" -type f ! -perm 0444 -print -quit)" \
  || fail "cannot scan worm modes: $WORM_ROOT"
[ -z "$bad_mode" ] || fail "worm file is not READ_ONLY_0444 (untouched policy): $bad_mode"

git diff --check || fail "git diff --check failed"

echo "GATE_OK"
