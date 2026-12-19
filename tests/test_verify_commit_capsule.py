# AST-Hex: 0x0M3G::3513::1621::DEV_CAPS_TEST
# HEX-6D: [+1, +1, 0, -2, +1, -1] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
from pathlib import Path
from typing import Any
import pytest
from ops.ci.verify_commit_capsule import compute_tree_manifest, verify_capsule

def _seed(tmp_path: Path) -> tuple[Path, str, list[str]]:
    d = tmp_path / "skill"; (d / "references").mkdir(parents=True)
    (d / "SKILL.md").write_text("# S\nline1\n", encoding="utf-8")
    (d / "references/a.md").write_text("a\n", encoding="utf-8")
    sha, f = compute_tree_manifest(d)
    return d, sha, sorted(f)

def _cap(sha: str, sib: list[str]) -> dict[str, Any]:
    return {"schema":"omega.commit_capsule.v1","lease":{"base_tree_sha256":sha,"expected_siblings":sib},"ops":[{"op":"patch","path":"SKILL.md"}],"invariants":{"guard_mode":"FAIL_CLOSED","preserve_unlisted_siblings":True,"baseline_policy":"READ_ONLY_0444","hex_6d":[1,1,0,-2,1,-1]},"rollback_token":"rbk_"+"b"*64}

def test_capsule_modes(tmp_path: Path) -> None:
    d, sha, sib = _seed(tmp_path)
    assert verify_capsule(_cap(sha, sib), d)["bd4_verdict"] == "TRUE"
    (d / "SKILL.md").write_bytes((d / "SKILL.md").read_text().replace("\n", "\r\n").encode())
    assert verify_capsule(_cap(sha, sib), d)["live_tree_sha256"] == sha
    assert verify_capsule(_cap(sha, sib + ["references/missing.md"]), d)["bd4_verdict"] == "BOTH"
    (d / "SKILL.md").write_text("# S\ndrifted\n", encoding="utf-8")
    assert verify_capsule(_cap(sha, sib), d)["bd4_verdict"] == "BOTH"
    bad_del = _cap(sha, sib); bad_del["ops"].append({"op":"delete","path":"references/a.md"})
    assert verify_capsule(bad_del, d)["bd4_verdict"] == "FALSE"
    assert verify_capsule(_cap("", sib), d)["bd4_verdict"] == "NEITHER"
    bad_rbk = _cap(sha, sib); bad_rbk["rollback_token"] = "rbk_short"
    assert verify_capsule(bad_rbk, d)["bd4_verdict"] == "FALSE"
