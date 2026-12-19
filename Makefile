SHELL := /bin/bash
.PHONY: verify-jepa verify-v63-v65 check-baseline check-manifest check-metrics check-worm-parity check-cassandra
BASELINE_DIR ?= /var/lib/omega/G_Universal_Baseline
MANIFEST_PATH ?= ops/math_ingestion/jepa_bd4_manifest.json
METRICS_URL ?= http://127.0.0.1:9100/metrics
EXPECTED_SERIES ?= 8
RECEIPT_PATH ?= /var/lib/omega/worm/sp-jepa-06/melusine/receipt_759f431.json
CASSANDRA_IP ?=
verify-jepa: check-baseline check-manifest check-metrics check-worm-parity
	@echo "VERIFY-JEPA OK"
check-baseline:
	@test -d "$(BASELINE_DIR)" || { echo "MISSING BASELINE_DIR: $(BASELINE_DIR)" >&2; exit 1; }
	@BAD=$$(find "$(BASELINE_DIR)" -type f ! -perm 0444); test -z "$$BAD" || { echo "$$BAD" >&2; exit 1; }
check-manifest:
	@python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert d.get(\"schema\")==\"SP-JEPA-01-BD4-v1\" and all(e.get(\"bd4_state\") in {\"TRUE\",\"FALSE\",\"BOTH\",\"NEITHER\"} for e in d[\"entries\"])" "$(MANIFEST_PATH)"
check-metrics:
	@C=$$(curl -sf "$(METRICS_URL)" | grep -c "^omega_jepa_" || true); echo "observed_series=$$C"; test "$$C" -eq "$(EXPECTED_SERIES)"
check-worm-parity:
	@python3 scripts/verify_worm_parity.py "$(RECEIPT_PATH)"
check-cassandra:
	@tailscale ping -c 2 "$(CASSANDRA_IP)"

verify-v63-v65:
	@python3 ops/ci/audit_skill_organism_graph.py --input manifests/skill_organism_graph.json
	@python3 -m pytest -v tests/test_norm_lexifina_adapter.py tests/test_verify_commit_capsule.py tests/test_eroteme_pii_gate.py tests/test_validate_handshake_v1.py
	@python3 ops/privacy/eroteme_pii_gate.py --input manifests/eroteme_question_ledger.jsonl --denylist-file ~/.config/omega/pii_denylist.txt
