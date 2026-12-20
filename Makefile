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

# --- Wave S1 Guard Sync (CHK-3BP-PSPACE-220 / staged eb60ea8) ---
OMEGA_REPO_ROOT ?= $(CURDIR)

.PHONY: resolve-wave-s1-paths verify-wave-s1-header test-wave-s1-guards check-clean-tree verify-wave-s1-guards-and-tree

resolve-wave-s1-paths:
	@test -d "$(OMEGA_REPO_ROOT)/tests"

verify-wave-s1-header:
	@test -f "$(OMEGA_REPO_ROOT)/.github/workflows/wave-s1-verify.yml"

test-wave-s1-guards:
	@pytest -q tests/test_resolve_omega_paths.py tests/test_make_check_clean_tree.py tests/test_make_verify_wave_s1_guards_and_tree.py tests/test_wave_s1_guards_sync.py tests/test_wave_s1_item4_baseline_and_ip_hygiene.py

check-clean-tree:
	@test -z "$$(git -C "$(OMEGA_REPO_ROOT)" status --porcelain -- Makefile .github/workflows/wave-s1-verify.yml tests/test_make_verify_wave_s1_guards_and_tree.py tests/test_wave_s1_guards_sync.py tests/test_wave_s1_item4_baseline_and_ip_hygiene.py)"

verify-wave-s1-guards-and-tree:
	@$(MAKE) resolve-wave-s1-paths OMEGA_REPO_ROOT="$(OMEGA_REPO_ROOT)"
	@$(MAKE) verify-wave-s1-header OMEGA_REPO_ROOT="$(OMEGA_REPO_ROOT)"
	@$(MAKE) test-wave-s1-guards OMEGA_REPO_ROOT="$(OMEGA_REPO_ROOT)"
	@$(MAKE) check-clean-tree OMEGA_REPO_ROOT="$(OMEGA_REPO_ROOT)"
