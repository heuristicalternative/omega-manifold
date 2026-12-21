# CHK-LLM-ASM-197..202 Deployment & Verification Runbook

- **AST-Hex Range:** `0x0M3G::3512::1300` .. `0x0M3G::3512::1418` (`HARNESS_REGISTRY V54`)
- **Manifold Coordinate:** `[Omega:Layer-S3:Archive:Final-Bundle-V54-202]`
- **Zero-Sum 6D HEX:** `[+3, -1, -2, +1, -1, 0]` (`sum = 0`)
- **Baseline Policy:** `G_Universal_Baseline` strictly `READ_ONLY_0444`

## 1. Pandora (`192.0.2.20`) Live Tier-2 Promotion
1. Stage and verify all artifacts: `bash scripts/materialize_and_verify_chk197.sh`
2. Run live Tier-2 verification and seal: `bash scripts/run_pandora_tier2_promotion_197.sh`

## 2. Melusine (`192.0.2.10`) `HW-DEF-14` Wake & Replay
1. Start or trigger the Tailscale/Nostr wake watcher: `python3 ops/daemons/melusine_tailscale_nostr_wake_daemon.py --target-host melusine --target-ip 192.0.2.10 --execute-ssh-replay`
2. On wake, `scripts/run_hw_def_14_melusine_replay.sh` runs `CHK-177..196` promotion, `pytest -v`, `amtool` route verification, QEMU/KVM `COM1` benchmarks, and read-only BIOS/UEFI USB standby power + wireless keyboard dongle wakeup inspection.

## 3. Cross-Node Mesh Parity & Transfinite Closure (`omega_1 + omega_2 + omega_3`)
- Run `python3 scripts/sync_and_verify_chk198_mesh_parity.py` across `melusine`, `pandora`, and `cassandra` (with WSL2/DrvFs `findmnt` mount parity).
- Seal WORM receipts strictly in conjunctive **Ed25519 -> ML-DSA-65** signature order with `0444` permissions and `chattr +i` on native Linux filesystems.
