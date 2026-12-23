#!/usr/bin/env bash
set -euo pipefail

REPO="/home/dante/Documents/OmegaManifold_Local"
ENV_FILE="$REPO/ops/stigmergy/candidates/opencode_routing.env"
LIVE_TICK="$REPO/ops/stigmergy/omega_worker_tick.sh"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

exec "$LIVE_TICK" "$@"
