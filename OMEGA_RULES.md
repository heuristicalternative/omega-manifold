# OMEGA_RULES.md
- Always run `omega-spore` first.
- Never mutate `/var/lib/omega/worm` (`READ_ONLY_0444`).
- Run checksums, diffs, and pytest locally; pass only compact summaries to cloud models.
- Record state changes as 1-line JSONL appends in `ops/stigmergy/wave_s1_chk_3bp_pspace_220.jsonl`.
