# AST-Hex: 0x0M3G::3513::1649::TASK_PII_GATE
# HEX-6D: [+1, +1, 0, -2, +1, -1] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any

BLOCK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("tailscale_cgnat_ip", re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")),
    ("rfc1918_lan_ip", re.compile(r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
    ("unix_home_path", re.compile(r"(?:/home/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+)")),
    ("windows_user_path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+")),
    ("private_key_pem", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("nsec_nostr_secret", re.compile(r"\bnsec1[023456789acdefghjklmnpqrstuvwxyz]{20,}\b")),
    ("phone_like", re.compile(r"(?<!\w)\+\d{1,3}[\s.-]?\d{1,4}(?:[\s.-]?\d{2,4}){2,3}\b")),
)

def scan_record_for_leaks(record: Any, path: str = "$") -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    if isinstance(record, str):
        for name, pat in BLOCK_PATTERNS:
            if pat.search(record): hits.append({"path": path, "rule": name})
    elif isinstance(record, dict):
        for k, v in record.items(): hits.extend(scan_record_for_leaks(v, f"{path}.{k}"))
    elif isinstance(record, list):
        for i, v in enumerate(record): hits.extend(scan_record_for_leaks(v, f"{path}[{i}]"))
    return hits

def validate_public_jsonl(input_path: Path, extra_denylist: tuple[str, ...] = ()) -> dict[str, Any]:
    violations, checked = [], 0
    for idx, ln in enumerate(input_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not ln.strip(): continue
        checked += 1
        rec = json.loads(ln)
        if rec.get("privacy_tier") != "CONCEPTUAL_PUBLIC":
            violations.append({"line": idx, "rule": "privacy_tier_not_conceptual_public"})
        for h in scan_record_for_leaks(rec): violations.append({"line": idx, **h})
        low = ln.lower()
        for tok in extra_denylist:
            if tok and tok.lower() in low: violations.append({"line": idx, "rule": "denylist_token_match"})
    return {"ok": not violations, "bd4_verdict": "TRUE" if not violations else "FALSE", "rows_checked": checked, "violations": violations}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--denylist-file", type=Path, default=None)
    a = ap.parse_args()
    deny = tuple(x.strip() for x in a.denylist_file.read_text(encoding="utf-8").splitlines() if x.strip()) if a.denylist_file and a.denylist_file.exists() else ()
    rep = validate_public_jsonl(a.input, deny)
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0 if rep["ok"] else 3

if __name__ == "__main__":
    raise SystemExit(main())
