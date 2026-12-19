import hashlib
import json
import sys
from pathlib import Path

receipt_path = Path(sys.argv[1])
receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
artifacts = receipt.get("artifacts", {})
if not isinstance(artifacts, dict) or not artifacts:
    raise SystemExit("receipt artifacts missing")

for path_str, expected in artifacts.items():
    p = Path(path_str)
    if not p.exists():
        raise SystemExit(f"missing artifact: {p}")
    raw = p.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    raw_hash = hashlib.sha256(raw).hexdigest()
    lf_hash = hashlib.sha256(lf).hexdigest()
    if raw_hash != expected["raw_sha256"]:
        raise SystemExit(f"raw_sha256 mismatch for {p}")
    if lf_hash != expected["lf_sha256"]:
        raise SystemExit(f"lf_sha256 mismatch for {p}")
    print(f"OK: {p} (raw+lf match)")
