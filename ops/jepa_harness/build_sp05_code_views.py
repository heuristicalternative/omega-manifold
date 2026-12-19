from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = [
    ("wasi_gate", "crates/omega-jepa-gate-wasi/src/phs_hocbf.rs", "0x0M3G::3513::1550::TASK"),
    ("sadl_cert", "crates/omega-jepa-gate-wasi/src/sadl_whitening.rs", "0x0M3G::3513::1552::MTASK"),
    ("braid_weave", "ops/jepa_harness/jepa_sp04_braid_weave.py", "0x0M3G::3513::1562::SP"),
]

def main() -> None:
    views = []
    for name, rel, ast_hex in TARGETS:
        fp = ROOT / rel
        if not fp.exists():
            continue
        digest = hashlib.sha256(fp.read_bytes()).hexdigest()[:16]
        views.append({
            "view_id": name,
            "ast_hex": ast_hex,
            "path": rel,
            "sha256_16": digest,
            "anchor_loss": "NTP_OR_MLM_REQUIRED",
            "bd4_lane": "NEITHER",
        })
    out = ROOT / "ops/jepa_harness/sp05_code_views_manifest.json"
    out.write_text(json.dumps({"schema": "SP-JEPA-05-VIEWS-v1", "views": views}, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(views)} views)")

if __name__ == "__main__":
    main()
