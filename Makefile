SHELL := /bin/bash
.PHONY: verify-jepa check-baseline check-manifest check-metrics check-worm-parity check-cassandra
BASELINE_DIR ?= /var/lib/omega/G_Universal_Baseline
MANIFEST_PATH ?= ops/math_ingestion/jepa_bd4_manifest.json
METRICS_URL ?= http://127.0.0.1:9100/metrics
EXPECTED_SERIES ?= 8
RECEIPT_PATH ?= /var/lib/omega/worm/sp-jepa-06/melusine/receipt_759f431.json
CASSANDRA_IP ?= 100.79.90.16
verify-jepa: check-baseline check-manifest check-metrics check-worm-parity
	@echo "VERIFY-JEPA OK"
check-baseline:
	@BAD=$$(find "$(BASELINE_DIR)" -type f ! -perm 0444 2>/dev/null || true); test -z "$$BAD" || { echo "$$BAD" >&2; exit 1; }
check-manifest:
	@python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert d.get(\"schema\")==\"SP-JEPA-01-BD4-v1\" and all(e.get(\"bd4_state\") in {\"TRUE\",\"FALSE\",\"BOTH\",\"NEITHER\"} for e in d[\"entries\"])" "$(MANIFEST_PATH)"
check-metrics:
	@C=$$(curl -sf "$(METRICS_URL)" | grep -c "^omega_jepa_" || true); echo "observed_series=$$C"; test "$$C" -eq "$(EXPECTED_SERIES)"
check-worm-parity:
	@python3 scripts/verify_worm_parity.py "$(RECEIPT_PATH)"
check-cassandra:
	@tailscale ping -c 2 "$(CASSANDRA_IP)"
