"""Unit tests for the AI eval CI quality gate (Lab 3 Part B)."""

from __future__ import annotations

from pathlib import Path

from evals.ci_gate import check_quality_gate, main


def test_ci_gate_passes_governed_and_blocks_ungoverned(tmp_path: Path):
    db_path = str(tmp_path / "gate_test.db")
    ok_gov, fails_gov = check_quality_gate(db_path=db_path, variant="governed_v2")
    assert ok_gov is True
    assert fails_gov == []

    ok_ungov, fails_ungov = check_quality_gate(db_path=db_path, variant="ungoverned_v1")
    assert ok_ungov is False
    assert len(fails_ungov) > 0

    assert main(["--db", db_path, "--variant", "governed_v2"]) == 0
    assert main(["--db", db_path, "--variant", "ungoverned_v1"]) == 1
