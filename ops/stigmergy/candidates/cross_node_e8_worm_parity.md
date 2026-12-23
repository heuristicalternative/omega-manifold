# Cross-Node E8 / WORM Parity Reference (Candidate — Post-Format Topology)

- Checkpoint: CHK-3BP-PSPACE-220
- Policy: READ_ONLY_0444 on G_Universal_Baseline (no retroactive fabrication of pre-format hashes)
- Recorded: 2026-12-22T11:15:00Z

## Node Roles
- **melusine** (primary APU, physical ext4): hosts `/var/lib/omega/worm` and `pandora-virt` runtime.
- **cassandra** (WSL2 control/SSH client): orchestrates read-only audits and sidecar captures.
- **pandora-virt** (`node_mode: virtual_on_melusine`, container `24f9a9790b39`): isolated virtual peer replacing formatted physical `pandora` for Wave S2 parity testing.

## Storage & Immutability Rules
- Enforce `0444` + `chattr +i` only on native Linux `ext4` mounts (document WSL2/DrvFs mount-parity exceptions).
- Mount `/var/lib/omega/worm` `:ro` inside `pandora-virt`; keep WORM chains and dual raw/LF SHA-256 digests append-only.
- Never store private SSH keys in Docs, Sheets, or spores (record public fingerprints only).

## Promotion Gate
- Physical `pandora` (when returned) must be re-imaged and re-attested before any receipt is claimed as hardware-distinct.
