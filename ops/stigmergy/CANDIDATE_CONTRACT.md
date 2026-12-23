# Omega Stigmergy Candidate Contract
- Working directory: /home/dante/Documents/OmegaManifold_Local (always use absolute paths or $OMEGA_ROOT).
- Write boundary: Autonomous/LLM edits go ONLY under ops/stigmergy/candidates/ unless explicitly promoted.
- Protected paths: Never modify /var/lib/omega/worm (READ_ONLY_0444) or systemd user units automatically.
- Routing order: (1) 0-token deterministic .cmd + verify_stigmergy_gate.sh -> (2) fast hosted *-free models with tight per-attempt timeout -> (3) local ollama/qwen2.5-coder:7b-16k under flock for offline/background fallback.
- Promotion gate: Run ops/stigmergy/candidates/verify_stigmergy_gate.sh and require GATE_OK before committing to mainline.
