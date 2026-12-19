# AST-Hex: 0x0M3G::3513::1545::TASK_ADAPTER
# Manifold: [Omega:Layer-S1:Norm:Adapter-Py]
# HEX-6D: [+1, +1, 0, -2, +1, -1] (sum = 0) | E8 <= 0.70710678 | Baseline: READ_ONLY_0444
"""Read-only Lexifina adapter: split BD4 lanes, bitemporal mesh lookup outside Git,
dual raw/LF SHA-256 parity, 24 GiB RAM-wall guard, and bounded 8-series .prom export.
"""
from __future__ import annotations
import argparse, hashlib, hmac, json, os, re, tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

AST_HEX_ADAPTER = "0x0M3G::3513::1545::TASK_ADAPTER"
AST_HEX_RE = re.compile(r"^0x0M3G::3513::[0-9]{4}::[A-Z0-9_]+$")
MANIFOLD_COORD = "[Omega:Layer-S1:Norm:Adapter-Py]"
HEX_6D_DEFAULT: tuple[int, ...] = (1, 1, 0, -2, 1, -1)
E8_CEILING = 0.70710678
TROPICAL_RAM_CAP_MIB = 24576
SUBMANIFOLD_ID = "SUBMANIFOLD://NORM.LEXIFINA.V1"
BASELINE_POLICY = "READ_ONLY_0444"
DEFAULT_MESH_HISTORY = Path.home() / ".config/omega/mesh_context_history.jsonl"

STD_LEAN_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
FORBIDDEN_TRUST_ESCAPES = frozenset({"sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler", "native_decide", "implemented_by"})
CANONICAL_FAMILIES = frozenset({"reference", "numbering", "wording", "logic", "outdated"})
LEGACY_TO_CANONICAL_FAMILY = {"structure": "reference", "text": "wording", "currency": "outdated"}
CONFLICT_LOGIC_KINDS = frozenset({
    "conflicting_rules", "conflicting_rule", "impossible_rules", "impossible_rule",
    "inverted_rules", "inverted_rule", "conflicting_definitions", "conflicting_definition",
})
MESH_ENV_VARS = {"melusine": "MELUSINE_IP", "cassandra": "CASSANDRA_IP", "pandora": "PANDORA_IP"}

def validate_hex_6d(hex_6d: Sequence[int]) -> list[int]:
    vals = list(hex_6d)
    if len(vals) != 6 or any(not isinstance(v, int) or isinstance(v, bool) for v in vals):
        raise ValueError(f"HEX-6D must contain exactly 6 integers, got: {hex_6d!r}")
    if sum(vals) != 0:
        raise ValueError(f"HEX-6D invariant violated: {vals} (sum={sum(vals)})")
    return vals

def validate_ast_hex(ast_hex: str) -> str:
    if not AST_HEX_RE.match(ast_hex):
        raise ValueError(f"Invalid AST-Hex header for block 3513: {ast_hex!r}")
    return ast_hex

def dual_sha256_bytes(payload: bytes) -> dict[str, str]:
    lf = payload.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return {"raw_sha256": hashlib.sha256(payload).hexdigest(), "lf_sha256": hashlib.sha256(lf).hexdigest()}

@dataclass(frozen=True)
class MeshResolution:
    node: str
    ip: str
    source: str
    valid_from: str | None = None
    role: str | None = None

def resolve_mesh_node(node: str, history_path: Path | None = None, as_of: str | None = None) -> MeshResolution:
    env_var = MESH_ENV_VARS.get(node)
    if env_var and os.environ.get(env_var):
        return MeshResolution(node=node, ip=os.environ[env_var].strip(), source="env")
    hp = history_path if history_path is not None else DEFAULT_MESH_HISTORY
    if hp.exists():
        matches = []
        for ln in hp.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            rec = json.loads(ln)
            if rec.get("node") != node:
                continue
            vf, vt = rec.get("valid_from"), rec.get("valid_to")
            if (as_of is not None and vf and vf <= as_of and (vt is None or as_of < vt)) or (as_of is None and vt is None):
                matches.append(rec)
        if matches:
            matches.sort(key=lambda r: (r.get("valid_from") or "", r.get("recorded_at") or ""))
            head = matches[-1]
            return MeshResolution(node=node, ip=str(head["tailscale_ip"]), source="bitemporal_head", valid_from=head.get("valid_from"), role=head.get("role"))
    raise KeyError(f"No env override or bitemporal HEAD for node {node!r} (checked {hp})")

def route_bd4_lanes(family: str, kind: str, basis: str, axioms_used: Sequence[str], speclock_ast_hash: str | None, has_screen_note: bool = False) -> tuple[str, str, float, str, bool]:
    raw_fam = family.strip().lower()
    legacy = raw_fam in LEGACY_TO_CANONICAL_FAMILY
    canon = LEGACY_TO_CANONICAL_FAMILY.get(raw_fam, raw_fam)
    aset = set(axioms_used)
    if (aset & FORBIDDEN_TRUST_ESCAPES) or not aset.issubset(STD_LEAN_AXIOMS):
        return ("FALSE", "FALSE", 0.0, canon, legacy)
    if canon not in CANONICAL_FAMILIES:
        raise ValueError(f"Unknown Lexifina fault family: {family!r}")
    bn = basis.strip().lower()
    if bn not in {"proved", "mechanical", "reading"}:
        raise ValueError(f"Unknown Lexifina basis: {basis!r}")
    nk = re.sub(r"[\s\-]+", "_", kind.strip().lower())
    if canon == "logic" and (nk in CONFLICT_LOGIC_KINDS or has_screen_note):
        return ("BOTH", "BOTH", 0.45, canon, legacy)
    if canon == "outdated" and "unconstitutional" in nk:
        return ("BOTH", "BOTH", 0.45, canon, legacy)
    if bn == "proved":
        return ("TRUE" if speclock_ast_hash else "NEITHER", "NEITHER", 0.45, canon, legacy)
    return ("NEITHER", "NEITHER", 0.35 if bn == "mechanical" else 0.25, canon, legacy)

def build_worm_receipt_anchor(pre_sha256: str, record_body: Mapping[str, Any], *, hmac_key: bytes | None = None, allow_dev_hmac: bool = False, rollback_token: str | None = None) -> dict[str, Any]:
    rec_sha = hashlib.sha256(json.dumps(record_body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    if rollback_token is not None and not re.match(r"^rbk_[0-9a-f]{64}$", rollback_token):
        raise ValueError(f"Invalid rollback token format: {rollback_token!r}")
    if hmac_key is not None:
        if not allow_dev_hmac:
            raise ValueError("Set allow_dev_hmac=True explicitly for offline NON_PRODUCTION_DEV_HMAC tests.")
        return {"pre_sha256": pre_sha256, "record_sha256": rec_sha, "signature_scheme": "NON_PRODUCTION_DEV_HMAC", "dev_hmac_sha256": hmac.new(hmac_key, f"{pre_sha256}:{rec_sha}".encode("ascii"), hashlib.sha256).hexdigest(), "rollback_token": rollback_token}
    return {"pre_sha256": pre_sha256, "record_sha256": rec_sha, "signature_scheme": "Ed25519+ML-DSA-65", "signature_status": "PENDING_EXTERNAL_SIGNER", "rollback_token": rollback_token}

def adapt_lexifina_row(row: Mapping[str, Any], *, pre_sha256: str, commit_sha: str = "07d1dc1", release_point: str = "USC 119-149 (2026-11-23); eCFR 2026-12-03", repo: str = "lexifina/lean-us-law", ram_budget_mib: float = 2048.0, ast_hex_header: str = AST_HEX_ADAPTER, hex_6d: Sequence[int] = HEX_6D_DEFAULT, hmac_key: bytes | None = None, allow_dev_hmac: bool = False, rollback_token: str | None = None) -> dict[str, Any]:
    if ram_budget_mib > TROPICAL_RAM_CAP_MIB:
        raise ValueError(f"GAP-NORM-01 RAM wall breach: {ram_budget_mib} > {TROPICAL_RAM_CAP_MIB} MiB")
    valid_hex = validate_hex_6d(hex_6d)
    valid_ast = validate_ast_hex(ast_hex_header)
    raw_fam, kind, basis = str(row["family"]), str(row["kind"]), str(row["basis"])
    axioms = list(row.get("lean4_axioms_used", ["propext", "Classical.choice", "Quot.sound"]))
    speclock = row.get("speclock_ast_hash")
    ml, bl, cc, cf, leg = route_bd4_lanes(raw_fam, kind, basis, axioms, speclock, bool(row.get("screen_note")))
    known = {"family","kind","basis","screen_note","featured","authority_note","akn_work_uri","lean4_axioms_used","speclock_ast_hash","is_open_textured"}
    extra = {k: v for k, v in row.items() if k not in known}
    extra["original_family"] = raw_fam
    body: dict[str, Any] = {
        "ast_hex_header": valid_ast, "manifold_coord": MANIFOLD_COORD, "hex_6d": valid_hex,
        "e8_ceiling": E8_CEILING, "baseline_policy": BASELINE_POLICY, "submanifold_id": SUBMANIFOLD_ID,
        "source_snapshot": {"repo": repo, "commit_sha": commit_sha, "release_point": release_point, "license": "CC0-1.0"},
        "provision_anchor": {"akn_work_uri": str(row.get("akn_work_uri", "")), "raw_source_fields": extra},
        "lexifina_fault": {"family": cf, "kind": kind, "basis": basis.strip().lower(), "screen_note": row.get("screen_note"), "featured": bool(row.get("featured", False)), "schema_legacy": leg},
        "provenance_4field": {"verification_contestation_state": {"lean4_axioms_used": axioms, "speclock_ast_hash": speclock}},
        "bd4_quarantine": {"model_lane": ml, "binding_law_lane": bl, "nars_frequency": 0.0 if ml == "FALSE" else (0.5 if ml in {"BOTH","NEITHER"} else 0.9), "nars_confidence": cc},
        "sheaf_status": {"h1_coboundary": None, "h2_holonomy_defect": None, "h3_pentagon_defect": None, "ram_budget_mib": float(ram_budget_mib)},
    }
    body["worm_receipt_anchor"] = build_worm_receipt_anchor(pre_sha256, body, hmac_key=hmac_key, allow_dev_hmac=allow_dev_hmac, rollback_token=rollback_token)
    return body

def render_bounded_prom(records: Sequence[Mapping[str, Any]], node_name: str) -> str:
    sn = re.sub(r"[^a-zA-Z0-9_.-]", "_", node_name)
    mc = {"TRUE": 0, "FALSE": 0, "BOTH": 0, "NEITHER": 0}
    bn = bb = bf = leg = 0
    for r in records:
        q = r["bd4_quarantine"]
        mc[q["model_lane"]] = mc.get(q["model_lane"], 0) + 1
        bl = q["binding_law_lane"]
        bn += int(bl == "NEITHER"); bb += int(bl == "BOTH"); bf += int(bl == "FALSE")
        leg += int(bool(r["lexifina_fault"].get("schema_legacy")))
    return "\n".join([
        "# HELP omega_norm_records_total Bounded NORM_SUBMANIFOLD count by BD4 model lane.",
        "# TYPE omega_norm_records_total gauge",
        *[f'omega_norm_records_total{{node="{sn}",bd4_model_lane="{k}"}} {mc[k]}' for k in ("TRUE","FALSE","BOTH","NEITHER")],
        f'omega_norm_binding_law_neither_total{{node="{sn}"}} {bn}',
        f'omega_norm_binding_law_both_total{{node="{sn}"}} {bb}',
        f'omega_norm_binding_law_false_total{{node="{sn}"}} {bf}',
        f'omega_norm_legacy_schema_rows_total{{node="{sn}"}} {leg}',
    ]) + "\n"

def _atomic_write(dest: Path, text: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".norm_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text); fh.flush(); os.fsync(fh.fileno())
        os.replace(tmp, dest)
    except Exception:
        if os.path.exists(tmp): os.unlink(tmp)
        raise

def adapt_lexifina_file(input_path: Path, out_dir: Path, *, node_name: str = "melusine", commit_sha: str = "07d1dc1", ram_budget_mib: float = 2048.0) -> dict[str, Any]:
    raw = input_path.read_bytes()
    digests = dual_sha256_bytes(raw)
    text = raw.decode("utf-8")
    rows = [json.loads(ln) for ln in text.splitlines() if ln.strip()] if input_path.suffix.lower() == ".jsonl" else (json.loads(text) if isinstance(json.loads(text), list) else [json.loads(text)])
    recs = [adapt_lexifina_row(r, pre_sha256=digests["lf_sha256"], commit_sha=commit_sha, ram_budget_mib=ram_budget_mib) for r in rows]
    _atomic_write(out_dir / "norm_lexifina_adapted.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in recs))
    _atomic_write(out_dir / "omega_norm_lexifina.prom", render_bounded_prom(recs, node_name))
    return {"input_digests": digests, "record_count": len(recs)}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--node", default="melusine")
    ap.add_argument("--commit-sha", default="07d1dc1")
    ap.add_argument("--ram-budget-mib", type=float, default=2048.0)
    ap.add_argument("--mesh-history", type=Path, default=None)
    args = ap.parse_args()
    node = resolve_mesh_node(args.node, history_path=args.mesh_history)
    out = adapt_lexifina_file(args.input, args.out_dir, node_name=args.node, commit_sha=args.commit_sha, ram_budget_mib=args.ram_budget_mib)
    out["resolved_node"] = {"node": node.node, "source": node.source, "valid_from": node.valid_from}
    print(json.dumps(out, sort_keys=True, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
