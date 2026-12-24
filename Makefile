.PHONY: clean task-sync-02-verify

SKILLS_ROOT ?= skills
RECEIPT_PATH ?= artifacts/task_sync_02_receipt.json
SCHEMA_PATH ?= schemas/task_sync_02_receipt.schema.json
STRICT_CLEAN ?= 0
ALLOW_NON_REPO_CLEAN ?= 0

clean:
	@set -euo pipefail; \
	python3 scripts/clean_receipt.py \
		--receipt-path "$(RECEIPT_PATH)" \
		--strict "$(STRICT_CLEAN)" \
		--allow-non-repo "$(ALLOW_NON_REPO_CLEAN)"

task-sync-02-verify:
	@set -euo pipefail; \
	python3 apply_task_sync_02_hitl_3bp_16.py --skills-root "$(SKILLS_ROOT)" --json >/dev/null
