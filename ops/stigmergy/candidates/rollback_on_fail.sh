#!/usr/bin/env bash
# rollback_on_fail.sh — proposal-only post-promotion rollback guard.
#
# Given a pre-promotion commit SHA (or HEAD, inspected, when omitted) and a
# post-promotion failure signal (tick exit status, candidate gate result, or
# the latest exit_code in the stigmergy ledger), this script:
#   1. reverts the pre-promotion commit cleanly with `git revert --no-edit`, and
#   2. quarantines the offending task/candidate path into
#      ops/stigmergy/queue_quarantine/.
#
# Under --dry-run nothing is mutated: a rollback plan is printed instead.
#
# Safety: refuses a dirty worktree for any file the revert would touch, refuses
# any in-progress merge/revert, never touches /var/lib/omega/worm, and verifies
# after the fact that worm files remain readable and READ_ONLY_0444. This script
# does not modify existing scripts, systemd units, or the worm tree; it only
# creates its own quarantine dir and appends one ledger line when it executes.

set -euo pipefail

OMEGA_ROOT="${OMEGA_ROOT:-/home/dante/Documents/OmegaManifold_Local}"
WORM_ROOT="${WORM_ROOT:-/var/lib/omega/worm}"
LEDGER_REL="ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl"
QUAR_REL="ops/stigmergy/queue_quarantine"

usage() {
  cat <<'USAGE'
usage: rollback_on_fail.sh [options] [PRE_PROMO_SHA]

  --dry-run             print the rollback plan; mutate nothing
  --sha SHA             pre-promotion commit to revert (default: inspect HEAD)
  --tick-exit RC        post-promotion tick exit status (non-zero => failure)
  --gate RESULT         candidate gate result: GATE_OK | GATE_FAIL
  --gate-result FILE    read GATE_OK / GATE_FAIL from a gate output file
  --offender PATH       task/candidate path to quarantine (default: the last
                        log_path/artifact recorded in the ledger)
  --ledger FILE         ledger to consult
                        (default: ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl)
  --quarantine-dir DIR  quarantine destination
                        (default: ops/stigmergy/queue_quarantine)
  -h, --help            this text

With no failure signal given, the latest exit_code in the ledger is checked.
Exit codes: 0 no failure detected, or a dry-run plan whose preflight passes,
            1 usage / preflight error (nothing was changed; a dry-run plan is
              still printed before a preflight refusal),
            2 rollback executed (revert + quarantine),
            3 revert attempted but `git revert` failed; quarantine still ran.
USAGE
}

die() {
  echo "ROLLBACK_GUARD_FAIL: $*" >&2
  exit 1
}

DRY_RUN=0
SHA_ARG=""
TICK_EXIT=""
GATE_RESULT=""
GATE_FILE=""
OFFENDER=""
LEDGER="$OMEGA_ROOT/$LEDGER_REL"
QUAR_DIR="$OMEGA_ROOT/$QUAR_REL"

while (($# > 0)); do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --sha) [[ $# -ge 2 ]] || die "--sha requires a value"; SHA_ARG="$2"; shift 2 ;;
    --sha=*) SHA_ARG="${1#--sha=}"; shift ;;
    --tick-exit) [[ $# -ge 2 ]] || die "--tick-exit requires a value"; TICK_EXIT="$2"; shift 2 ;;
    --tick-exit=*) TICK_EXIT="${1#--tick-exit=}"; shift ;;
    --gate) [[ $# -ge 2 ]] || die "--gate requires a value"; GATE_RESULT="$2"; shift 2 ;;
    --gate=*) GATE_RESULT="${1#--gate=}"; shift ;;
    --gate-result) [[ $# -ge 2 ]] || die "--gate-result requires a value"; GATE_FILE="$2"; shift 2 ;;
    --gate-result=*) GATE_FILE="${1#--gate-result=}"; shift ;;
    --offender) [[ $# -ge 2 ]] || die "--offender requires a value"; OFFENDER="$2"; shift 2 ;;
    --offender=*) OFFENDER="${1#--offender=}"; shift ;;
    --ledger) [[ $# -ge 2 ]] || die "--ledger requires a value"; LEDGER="$2"; shift 2 ;;
    --ledger=*) LEDGER="${1#--ledger=}"; shift ;;
    --quarantine-dir) [[ $# -ge 2 ]] || die "--quarantine-dir requires a value"; QUAR_DIR="$2"; shift 2 ;;
    --quarantine-dir=*) QUAR_DIR="${1#--quarantine-dir=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    --*) die "unknown option: $1 (try --help)" ;;
    *) [[ -z "$SHA_ARG" ]] || die "unexpected extra argument: $1"; SHA_ARG="$1"; shift ;;
  esac
done

# --- repository ------------------------------------------------------------
REPO_TOP="$(git -C "$OMEGA_ROOT" rev-parse --show-toplevel 2>/dev/null)" \
  || die "not a git repository: $OMEGA_ROOT"
cd "$REPO_TOP" || die "cannot cd to $REPO_TOP"

if git rev-parse -q --verify REVERT_HEAD >/dev/null; then
  die "a git revert is already in progress; finish or abort it first"
fi
if git rev-parse -q --verify MERGE_HEAD >/dev/null; then
  die "a merge is in progress; finish it before rolling back"
fi

# --- pre-promotion commit: accept a SHA or inspect the latest commit -------
if [[ -n "$SHA_ARG" ]]; then
  SHA="$(git rev-parse --verify --quiet "${SHA_ARG}^{commit}")" \
    || die "unknown commit: $SHA_ARG"
else
  SHA="$(git rev-parse --verify --quiet HEAD^{commit})" \
    || die "no HEAD commit to inspect in $REPO_TOP"
fi
SHA_SHORT="$(git rev-parse --short "$SHA")"
SHA_SUBJECT="$(git log -1 --format='%s' "$SHA")"
HEAD_SHA="$(git rev-parse HEAD)"
HEAD_IS_PROMO="no"
[[ "$SHA" == "$HEAD_SHA" ]] && HEAD_IS_PROMO="yes"

REVERT_FILES="$(git show --format= --name-only "$SHA")"

# --- failure signal: tick exit status or candidate gate result -------------
FAILURE=0
REASONS=()

note_tick() {
  local rc="$1" src="$2"
  [[ "$rc" =~ ^-?[0-9]+$ ]] || die "$src must be an integer, got '$rc'"
  if [[ "$rc" -ne 0 ]]; then
    FAILURE=1
    REASONS+=("tick_exit=$rc($src)")
  else
    REASONS+=("tick_exit=0($src)")
  fi
}

note_gate() {
  local result="$1" src="$2"
  case "$result" in
    GATE_OK|OK|PASS|PASSED|0) REASONS+=("gate=$result($src)") ;;
    GATE_FAIL|FAIL|FAILED|1)
      FAILURE=1
      REASONS+=("gate=$result($src)")
      ;;
    *) die "unrecognised gate result '$result' from $src (expected GATE_OK or GATE_FAIL)" ;;
  esac
}

if [[ -n "$TICK_EXIT" ]]; then
  note_tick "$TICK_EXIT" "--tick-exit"
fi
if [[ -n "$GATE_RESULT" ]]; then
  note_gate "$GATE_RESULT" "--gate"
fi
if [[ -n "$GATE_FILE" ]]; then
  [[ -f "$GATE_FILE" ]] || die "gate result file not found: $GATE_FILE"
  if grep -q "GATE_FAIL" "$GATE_FILE"; then
    note_gate GATE_FAIL "$GATE_FILE"
  elif grep -q "GATE_OK" "$GATE_FILE"; then
    note_gate GATE_OK "$GATE_FILE"
  else
    die "no GATE_OK/GATE_FAIL marker in $GATE_FILE"
  fi
fi

ledger_last_exit() {
  python3 - "$1" <<'PY'
import json, sys

last = ""
with open(sys.argv[1], encoding="utf-8") as handle:
    for raw in handle:
        line = raw.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and "exit_code" in record:
            value = record.get("exit_code")
            if isinstance(value, int) and not isinstance(value, bool):
                last = str(value)
print(last)
PY
}

if [[ -z "$TICK_EXIT" && -z "$GATE_RESULT" && -z "$GATE_FILE" ]]; then
  [[ -f "$LEDGER" ]] || die "no failure signal given and ledger missing: $LEDGER"
  LAST_RC="$(ledger_last_exit "$LEDGER")"
  [[ -n "$LAST_RC" ]] || die "ledger has no exit_code; pass --tick-exit or --gate-result"
  note_tick "$LAST_RC" "$LEDGER_REL"
fi

if [[ "$FAILURE" -eq 0 ]]; then
  echo "NO_ROLLBACK: ${REASONS[*]}"
  exit 0
fi
echo "ROLLBACK_REQUIRED: ${REASONS[*]}" >&2

# --- offender path: pass --offender or infer from the ledger ---------------
ledger_last_path() {
  python3 - "$1" <<'PY'
import json, sys

last = ""
with open(sys.argv[1], encoding="utf-8") as handle:
    for raw in handle:
        line = raw.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict):
            continue
        for key in ("log_path", "artifact"):
            value = record.get(key)
            if isinstance(value, str) and value.strip():
                last = value.strip()
print(last)
PY
}

if [[ -z "$OFFENDER" && -f "$LEDGER" ]]; then
  OFFENDER="$(ledger_last_path "$LEDGER" || true)"
fi

OFFENDER_ABS=""
if [[ -n "$OFFENDER" ]]; then
  OFFENDER_ABS="$(realpath -m -- "$OFFENDER" 2>/dev/null || printf '%s' "$OFFENDER")"
  case "$OFFENDER_ABS" in
    "$WORM_ROOT"|"$WORM_ROOT"/*)
      die "refusing to quarantine anything under $WORM_ROOT: $OFFENDER_ABS" ;;
    "$REPO_TOP/$LEDGER_REL")
      die "refusing to quarantine the ledger itself: $OFFENDER_ABS" ;;
    "$QUAR_DIR"|"$QUAR_DIR"/*)
      echo "WARN offender already inside quarantine dir, skipping: $OFFENDER_ABS" >&2
      OFFENDER_ABS="" ;;
    "$0"|"$0"/*)
      die "refusing to quarantine the rollback script itself" ;;
  esac
fi

# --- preflight: refuse to revert over local changes ------------------------
OVERLAP=""
while IFS= read -r path; do
  [[ -n "$path" ]] || continue
  if [[ -n "$(git status --porcelain -- "$path")" ]]; then
    OVERLAP="$OVERLAP $path"
  fi
done <<< "$REVERT_FILES"
PREFLIGHT="ok"
if [[ -n "$OVERLAP" ]]; then
  PREFLIGHT="refuse: files changed by $SHA_SHORT have local modifications:$OVERLAP"
fi

touched_count=0
while IFS= read -r path; do
  [[ -n "$path" ]] && touched_count=$((touched_count + 1))
done <<< "$REVERT_FILES"

# --- plan (dry-run) or execute --------------------------------------------
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "=== ROLLBACK PLAN (dry-run; nothing executed) ==="
  echo "repo:               $REPO_TOP"
  echo "pre-promotion SHA:  $SHA ($SHA_SHORT)"
  echo "subject:            $SHA_SUBJECT"
  echo "HEAD is pre-promo:  $HEAD_IS_PROMO"
  echo "files touched:      $touched_count"
  git show --format= --name-only "$SHA" | head -n 20 | sed 's/^/  /'
  echo "failure signal:     ${REASONS[*]}"
  echo "preflight:          $PREFLIGHT"
  echo "step 1: git revert --no-edit $SHA"
  if [[ -n "$OFFENDER_ABS" ]]; then
    echo "step 2: mkdir -p $QUAR_DIR"
    echo "        mv $OFFENDER_ABS -> $QUAR_DIR/<ts>_$(basename "${OFFENDER_ABS%/}")"
  else
    echo "step 2: quarantine skipped (no offending path identified; pass --offender)"
  fi
  echo "step 3: verify $WORM_ROOT files stay readable and READ_ONLY_0444"
  echo "step 4: append one ledger line to $LEDGER_REL"
  echo "=== end plan (no changes made) ==="
  if [[ "$PREFLIGHT" != "ok" ]]; then
    echo "ROLLBACK_GUARD_FAIL: $PREFLIGHT" >&2
    exit 1
  fi
  exit 0
fi

[[ "$PREFLIGHT" == "ok" ]] || die "$PREFLIGHT"

echo "ROLLBACK_BEGIN sha=$SHA_SHORT reason=${REASONS[*]}"

REVERT_RC=0
if ! git revert --no-edit "$SHA"; then
  REVERT_RC=$?
  echo "ROLLBACK_GUARD_FAIL: git revert --no-edit $SHA_SHORT failed (rc=$REVERT_RC)" >&2
  echo "resolve the conflict, then run: git revert --abort" >&2
fi

# --- quarantine the offending task/candidate path --------------------------
QUAR_RESULT="skipped_no_offender"
if [[ -n "$OFFENDER_ABS" ]]; then
  if [[ ! -e "$OFFENDER_ABS" ]]; then
    QUAR_RESULT="skipped_missing_path"
    echo "WARN offender path already gone (revert may have removed it): $OFFENDER_ABS" >&2
  else
    mkdir -p "$QUAR_DIR"
    TS="$(date -u +%Y-%m-%dT%H:%M:%SZ | tr ':' '-')"
    DEST="$QUAR_DIR/${TS}_$(basename "${OFFENDER_ABS%/}")"
    if [[ -e "$DEST" ]]; then
      DEST="$DEST.$$"
    fi
    if mv -- "$OFFENDER_ABS" "$DEST"; then
      QUAR_RESULT="quarantined:$DEST"
      echo "QUARANTINED: $OFFENDER_ABS -> $DEST"
    else
      QUAR_RESULT="mv_failed"
      echo "ROLLBACK_GUARD_FAIL: could not quarantine $OFFENDER_ABS" >&2
    fi
  fi
fi

# --- post-check: worm tree untouched (readable + READ_ONLY_0444) ----------
WORM_OK=1
if [[ -d "$WORM_ROOT" ]]; then
  bad_mode="$(find "$WORM_ROOT" -type f ! -perm 0444 -print -quit 2>/dev/null || true)"
  bad_read="$(find "$WORM_ROOT" -type f ! -readable -print -quit 2>/dev/null || true)"
  if [[ -n "$bad_mode" || -n "$bad_read" ]]; then
    WORM_OK=0
    echo "ROLLBACK_GUARD_FAIL: worm tree changed (mode=${bad_mode:-ok} readable=${bad_read:-ok})" >&2
  fi
else
  WORM_OK=0
  echo "ROLLBACK_GUARD_FAIL: worm root missing: $WORM_ROOT" >&2
fi

# --- record the state change as a 1-line JSONL append ---------------------
log_ledger() {
  local event="$1" detail="$2"
  [[ -f "$LEDGER" ]] || return 0
  python3 - "$LEDGER" "$event" "$detail" "$SHA" "$REVERT_RC" "$QUAR_RESULT" <<'PY' \
    || echo "WARN: ledger append failed" >&2
import json, sys
from datetime import datetime, timezone

ledger, event, detail, sha, revert_rc, quar = sys.argv[1:7]
entry = {
    "checkpoint_id": "CHK-3BP-PSPACE-220",
    "wave": "S2_V71_CANDIDATE",
    "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "event": event,
    "mode": "rollback_guard",
    "detail": detail,
    "pre_promotion_sha": sha,
    "revert_exit_code": int(revert_rc),
    "quarantine": quar,
    "proposal_only": False,
    "baseline_mutation": False,
}
with open(ledger, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(entry, separators=(",", ":")) + "\n")
print(json.dumps(entry, separators=(",", ":")))
PY
}

if [[ "$REVERT_RC" -eq 0 && "$WORM_OK" -eq 1 ]]; then
  log_ledger "rollback_executed" "reasons=${REASONS[*]} quarantine=${QUAR_RESULT}"
  echo "ROLLBACK_OK sha=$SHA_SHORT quarantine=${QUAR_RESULT}"
  exit 2
fi

log_ledger "rollback_incomplete" "reasons=${REASONS[*]} quarantine=${QUAR_RESULT} revert_rc=${REVERT_RC} worm_ok=${WORM_OK}"
echo "ROLLBACK_INCOMPLETE sha=$SHA_SHORT revert_rc=${REVERT_RC} worm_ok=${WORM_OK}" >&2
exit 3
