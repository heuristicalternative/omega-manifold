#!/usr/bin/env python3
"""Validate Omega Manifold skill registries (config/skill_registry.json & manifests/skill_organism_graph.json)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PRIVATE_IP_RE = re.compile(r"\b(?:100\.64\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)")


def validate_registry(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []

    if isinstance(payload, dict) and ("l1_pillars" in payload or "occ_lease" in payload):
        lease = payload.get("occ_lease") or {}
        bd4_state = str(lease.get("bd4_state") or payload.get("bd4_state") or "UNKNOWN")
        pillars = payload.get("l1_pillars") or []
        coords = payload.get("coordinates") or []

        if len(pillars) > 20:
            errors.append(f"L1 pillar cap exceeded: {len(pillars)} > 20")
        for p in pillars:
            desc = str(p.get("description") or "")
            if len(desc.split()) > 75:
                warnings.append(f"MDL_OVER_CAP: {p.get('name', '<unnamed>')}")
            if PRIVATE_IP_RE.search(json.dumps(p)):
                errors.append(f"{p.get('name', '<unnamed>')}: hardcoded private/CGNAT IP")

        hex_ok = True
        hex_sums: list[int] = []
        for c in coords:
            vec = c.get("hex_6d")
            if not isinstance(vec, list) or len(vec) != 6 or sum(vec) != 0:
                hex_ok = False
                errors.append(f"{c.get('id', '<coord>')}: invalid 6D zero-sum HEX {vec}")
            else:
                hex_sums.append(sum(vec))

        if not lease.get("capsule_version") or not lease.get("writer"):
            errors.append("Missing CommitCapsule v1 OCC lease metadata")

        return {
            "path": str(path),
            "bd4_state": bd4_state,
            "l1_pillar_count": len(pillars),
            "coord_count": len(coords),
            "hex_6d_sum": hex_sums[0] if hex_sums else 0,
            "hex_6d_valid": hex_ok,
            "errors": errors,
            "warnings": warnings,
        }

    nodes = payload.get("nodes") or payload.get("skills") or payload.get("l1_pillars") or []
    active_l1 = [
        n for n in nodes
        if isinstance(n, dict) and str(n.get("layer", "L1")).upper() == "L1" and n.get("enabled", True) is not False
    ]
    if len(active_l1) > 20:
        errors.append(f"L1 pillar cap exceeded: {len(active_l1)} > 20")

    for entry in active_l1:
        name = entry.get("name") or entry.get("id") or "<unnamed>"
        desc = str(entry.get("description") or entry.get("mdl_description") or "")
        if len(desc.split()) > 75:
            warnings.append(f"MDL_OVER_CAP: {name}")
        if str(entry.get("ip_status", "")).upper() == "LEGACY" or PRIVATE_IP_RE.search(json.dumps(entry)):
            warnings.append(f"LEGACY_IP: {name}")
        vec = entry.get("hex_6d")
        if vec is not None and (not isinstance(vec, list) or len(vec) != 6 or sum(vec) != 0):
            errors.append(f"{name}: invalid 6D zero-sum HEX {vec}")

    return {
        "path": str(path),
        "bd4_state": str(payload.get("bd4_state") or "UNKNOWN"),
        "l1_pillar_count": len(active_l1),
        "coord_count": len(active_l1),
        "hex_6d_sum": 0,
        "hex_6d_valid": not errors,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("registry_path")
    parser.add_argument("--organism-graph", default="")
    parser.add_argument("--fail-on-warnings", action="store_true")
    args = parser.parse_args()

    res = validate_registry(Path(args.registry_path))
    print(f"Skill Registry Validation: {Path(args.registry_path).name}")
    print(f"  bd4_state: {res['bd4_state']}")
    print(f"  l1_pillar_count: {res['l1_pillar_count']}")
    print(f"  hex_6d_sum: {res['hex_6d_sum']} (valid={res['hex_6d_valid']})")

    all_errors = list(res["errors"])
    all_warnings = list(res["warnings"])

    graph_path = Path(args.organism_graph) if args.organism_graph else None
    if graph_path and graph_path.is_file():
        g_res = validate_registry(graph_path)
        all_errors.extend([f"[organism_graph] {e}" for e in g_res["errors"]])
        all_warnings.extend([f"[organism_graph] {w}" for w in g_res["warnings"]])

    for w in all_warnings:
        sys.stderr.write(f"WARN: {w}\n")
    for e in all_errors:
        sys.stderr.write(f"FAIL: {e}\n")

    if all_errors or (args.fail_on_warnings and all_warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
