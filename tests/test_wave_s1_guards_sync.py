from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_TARGETS = {
    "resolve-wave-s1-paths",
    "verify-wave-s1-header",
    "test-wave-s1-guards",
    "check-clean-tree",
    "verify-wave-s1-guards-and-tree",
}
EXPECTED_REQUIRED = {
    "tests/test_resolve_omega_paths.py",
    "tests/test_make_check_clean_tree.py",
    "tests/test_make_verify_wave_s1_guards_and_tree.py",
    "tests/test_wave_s1_guards_sync.py",
    "tests/test_wave_s1_item4_baseline_and_ip_hygiene.py",
}

def _extract_expected_guard_args(harness_path: Path) -> str:
    tree = ast.parse(harness_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "EXPECTED_GUARD_ARGS":
                    val = ast.literal_eval(node.value)
                    assert isinstance(val, str), "EXPECTED_GUARD_ARGS must evaluate to a string"
                    return val
    raise AssertionError("EXPECTED_GUARD_ARGS not found")

def _extract_makefile_guard_invocation(makefile_text: str) -> tuple[str, list[str]]:
    match = re.search(r"^test-wave-s1-guards:\s*\n\t@?pytest\s+(.+)$", makefile_text, flags=re.MULTILINE)
    assert match, "test-wave-s1-guards pytest recipe not found"
    raw = match.group(1).strip()
    return raw, shlex.split(raw)

def _find_standalone_workflow_steps(workflow_text: str) -> list[str]:
    forbidden = ("resolve-wave-s1-paths", "verify-wave-s1-header", "test-wave-s1-guards", "check-clean-tree")
    hits: list[str] = []
    m = re.search(r"^\s*steps:\s*$", workflow_text, flags=re.MULTILINE)
    if not m:
        return hits
    step_name, step_lines = "<unnamed>", []
    def flush() -> None:
        if not step_lines:
            return
        block = "\n".join(step_lines)
        if "verify-wave-s1-guards-and-tree" in block:
            return
        for t in forbidden:
            if re.search(rf"\b{re.escape(t)}\b", block):
                hits.append(f"{step_name}: {t}")
    for line in workflow_text[m.end():].splitlines():
        if re.match(r"^\s{6}-\s", line):
            flush()
            step_lines = [line]
            nm = re.match(r"^\s*-\s+name:\s*(.+)$", line)
            step_name = nm.group(1).strip().strip("'\"") if nm else "<unnamed>"
        elif step_lines:
            step_lines.append(line)
    flush()
    return hits

def test_makefile_targets_and_composite_chain() -> None:
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    phony_matches = re.findall(r"^\.PHONY:\s*(.+)$", mk, flags=re.MULTILINE)
    assert phony_matches
    phony = {tok for line in phony_matches for tok in line.split()}
    assert REQUIRED_TARGETS <= phony

    comp_m = re.search(r"^verify-wave-s1-guards-and-tree:\s*\n((?:\t.+\n?)+)", mk, flags=re.MULTILINE)
    assert comp_m
    body = comp_m.group(1)
    for sub in ("resolve-wave-s1-paths", "verify-wave-s1-header", "test-wave-s1-guards", "check-clean-tree"):
        assert sub in body

    _, tokens = _extract_makefile_guard_invocation(mk)
    assert EXPECTED_REQUIRED <= set(tokens)

    harness_tokens = shlex.split(_extract_expected_guard_args(REPO_ROOT / "tests/test_make_verify_wave_s1_guards_and_tree.py"))
    assert tokens == harness_tokens

    wf = (REPO_ROOT / ".github/workflows/wave-s1-verify.yml").read_text(encoding="utf-8")
    assert "verify-wave-s1-guards-and-tree" in wf
    assert _find_standalone_workflow_steps(wf) == []

def test_extract_makefile_guard_invocation_detects_drift() -> None:
    sample = ".PHONY: test-wave-s1-guards\ntest-wave-s1-guards:\n\t@pytest -q tests/test_resolve_omega_paths.py\n"
    _, tokens = _extract_makefile_guard_invocation(sample)
    assert not (EXPECTED_REQUIRED <= set(tokens))

def test_extract_expected_guard_args_rejects_stale_guard_list(tmp_path: Path) -> None:
    p = tmp_path / "test_make_verify_wave_s1_guards_and_tree.py"
    p.write_text('EXPECTED_GUARD_ARGS = "-q tests/test_resolve_omega_paths.py"\n', encoding="utf-8")
    assert shlex.split(_extract_expected_guard_args(p)) != ["-q", *sorted(EXPECTED_REQUIRED)]

@pytest.mark.parametrize("src", ['EXPECTED_GUARD_ARGS = ("-q",)', "EXPECTED_GUARD_ARGS = None", "EXPECTED_GUARD_ARGS = 42"])
def test_extract_expected_guard_args_rejects_non_string_assignments(tmp_path: Path, src: str) -> None:
    p = tmp_path / "test_make_verify_wave_s1_guards_and_tree.py"
    p.write_text(src + "\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="string"):
        _extract_expected_guard_args(p)

def test_extract_expected_guard_args_rejects_missing_definition(tmp_path: Path) -> None:
    p = tmp_path / "test_make_verify_wave_s1_guards_and_tree.py"
    p.write_text('OTHER = "-q"\n', encoding="utf-8")
    with pytest.raises(AssertionError, match="not found"):
        _extract_expected_guard_args(p)
