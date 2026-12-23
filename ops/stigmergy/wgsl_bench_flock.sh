#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 1 ]]; then
  echo "usage: $0 <command> [args...]" >&2
  exit 2
fi
LOCK_FILE="/run/lock/omega_melusine_igpu.lock"
mkdir -p "$(dirname "$LOCK_FILE")" 2>/dev/null || LOCK_FILE="/tmp/omega_melusine_igpu.lock"
exec flock -w 300 "$LOCK_FILE" "$@"
