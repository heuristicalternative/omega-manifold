#!/usr/bin/env python3
# AST-Hex: 0x0M3G::3515::2151::TASK | HEX-6D: [+1, -1, +2, -1, -1, 0] (sum = 0)
from __future__ import annotations
import hashlib, json, pathlib, sqlite3, sys, time

def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    db_path = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/omega_rhizome_worm.db")
    targets = [
        "wave_s2_blocked_chk_3bp_pspace_220.jsonl",
        "mirrors/skills_wave_s2_worm/wave_s2_blocked.sha256",
        "ops/math_ingestion/verify_3bp_sl2_gadgets.py",
        "tests/test_hw_def_3bp_01.py",
        "ops/prometheus/rules/omega_3bp_rules.yml",
        "ops/prometheus/tests/omega_3bp_rules_test.yml",
    ]
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS worm_receipts (
            rel_path TEXT, sha256 TEXT, mode_oct TEXT, ts_utc TEXT, status TEXT
        )
    """)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report = []
    for rel in targets:
        p = root / rel
        if not p.is_file():
            report.append({"path": rel, "status": "MISSING_BD4_NEITHER"})
            continue
        digest = sha256_file(p)
        mode = oct(p.stat().st_mode & 0o777)
        prev = conn.execute(
            "SELECT sha256 FROM worm_receipts WHERE rel_path=? ORDER BY rowid DESC LIMIT 1", (rel,)
        ).fetchone()
        status = "INIT" if prev is None else ("PARITY_OK" if prev[0] == digest else "DRIFT_BD4_BOTH")
        conn.execute("INSERT INTO worm_receipts VALUES (?,?,?,?,?)", (rel, digest, mode, now, status))
        report.append({"path": rel, "sha256": digest[:12], "mode": mode, "status": status})
    conn.commit()
    conn.close()
    print(json.dumps({"ast_hex": "0x0M3G::3515::2151::TASK", "hex6_sum": 0, "receipts": report}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
