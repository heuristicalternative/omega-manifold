#!/usr/bin/env bash
set -euo pipefail

RECEIPT_IN="${1:-ops/worm/sp_jepa_06_worm_receipt.json}"
WORM_ROOT="${2:-/var/lib/omega/worm/sp-jepa-06}"
BASELINE_DIR="${3:-/var/lib/omega/G_Universal_Baseline}"
NODES=(melusine pandora cassandra)

[ -f "${RECEIPT_IN}" ] || { echo "Missing receipt: ${RECEIPT_IN}" >&2; exit 1; }
if [ -d "${BASELINE_DIR}" ]; then
bad="$(find "${BASELINE_DIR}" -maxdepth 2 -type f ! -perm 0444 2>/dev/null | head -n 5 || true)"
[ -z "${bad}" ] || { echo "Non-0444 baseline files: ${bad}" >&2; exit 1; }
fi

raw_sha="$(sha256sum "${RECEIPT_IN}" | awk '{print $1}')"
lf_sha="$(tr -d '\r' < "${RECEIPT_IN}" | sha256sum | awk '{print $1}')"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

for node in "${NODES[@]}"; do
out_dir="${WORM_ROOT}/${node}"
mkdir -p "${out_dir}"
cp -f "${RECEIPT_IN}" "${out_dir}/receipt_${stamp}.json"
printf 'raw_sha256=%s\nlf_sha256=%s\n' "${raw_sha}" "${lf_sha}" > "${out_dir}/receipt_${stamp}.chain"
chmod 0444 "${out_dir}/receipt_${stamp}.json" "${out_dir}/receipt_${stamp}.chain"
fstype="$(findmnt -T "${out_dir}" -no FSTYPE 2>/dev/null | head -n 1 || echo unknown)"
echo "SEALED node=${node} fstype=${fstype} raw_sha256=${raw_sha}"
done
