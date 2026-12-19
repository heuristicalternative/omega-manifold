# AST-Hex: 0x0M3G::3513::1663::GAP_TEST_FIXT
# HEX-6D: [+1, +1, -1, -1, +1, -1] (sum = 0) | Baseline: READ_ONLY_0444
from __future__ import annotations
import hashlib, os
from pathlib import Path
from typing import Iterator
import pytest

def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

@pytest.fixture
def ro_baseline_and_worm_fixture(tmp_path: Path) -> Iterator[dict[str, object]]:
    b = tmp_path / "G_Universal_Baseline.ro"
    w = tmp_path / "worm_receipt.ro"
    b.write_text("OMEGA-CANARY-0xE8-50D-RO0444-FF135M\n", encoding="utf-8")
    w.write_text("worm-sentinel\n", encoding="utf-8")
    os.chmod(b, 0o444)
    os.chmod(w, 0o444)
    pre_b, pre_w = _sha(b), _sha(w)
    yield {"baseline_path": b, "worm_path": w, "baseline_sha256": pre_b, "worm_sha256": pre_w}
    assert _sha(b) == pre_b and (b.stat().st_mode & 0o222) == 0
    assert _sha(w) == pre_w and (w.stat().st_mode & 0o222) == 0

@pytest.fixture
def mesh_nodes() -> tuple[str, str, str]:
    return ("melusine", "pandora", "cassandra")
