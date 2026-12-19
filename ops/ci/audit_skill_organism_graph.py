# AST-Hex: 0x0M3G::3513::1660::TASK_ORG_AUDIT
# HEX-6D: [+1, +1, 0, -1, -1, 0] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

def audit_graph(data: dict[str, Any]) -> dict[str, Any]:
    errors, warnings = [], []
    if data.get("baseline_policy") != "READ_ONLY_0444": errors.append("baseline_policy must be READ_ONLY_0444")
    h = data.get("hex_6d", [])
    if not isinstance(h, list) or len(h) != 6 or sum(h) != 0: errors.append(f"bad hex_6d: {h!r}")
    pol = data.get("governance_policy", {}).get("profile_a_constrained_gemini", {})
    l1 = data.get("l1_pillars", []); names = [x["name"] for x in l1]; nset = set(names)
    if len(names) != len(nset): errors.append("duplicate L1 pillar")
    if len(names) > int(pol.get("max_l1_pillars", 20)): errors.append("L1 count exceeds Profile A cap")
    for x in l1:
        if int(x.get("desc_words_phase1", 0)) > int(pol.get("max_l1_desc_words", 75)): warnings.append(f"MDL_OVER_CAP:{x['name']}")
        if x.get("ip_status") == "LEGACY": warnings.append(f"LEGACY_IP:{x['name']}")
        for fl in x.get("audit_flags", []): warnings.append(f"FLAG:{x['name']}:{fl}")
    assigned = set()
    for org in data.get("organisms", []):
        for m in org.get("members", []):
            if m not in nset: errors.append(f"unknown member {m}")
            assigned.add(m)
    if nset - assigned: errors.append(f"unassigned: {sorted(nset - assigned)}")
    for d in data.get("l3_dormant_consolidated", []):
        if d.get("parent") not in nset: errors.append(f"missing parent for {d.get('name')}")
        if d.get("live_bundle_verified") is False: warnings.append(f"UNVERIFIED_SHARD:{d.get('name')}")
    return {"ok": not errors, "bd4_verdict": "TRUE" if not errors else "FALSE", "l1_count": len(names), "l3_count": len(data.get("l3_dormant_consolidated", [])), "error_count": len(errors), "warning_count": len(warnings), "errors": errors, "warnings": warnings}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=Path("manifests/skill_organism_graph.json"))
    rep = audit_graph(json.loads(ap.parse_args().input.read_text(encoding="utf-8")))
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0 if rep["ok"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
