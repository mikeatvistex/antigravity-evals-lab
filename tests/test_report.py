"""Unit tests for verbose runner output, case inspector, and detailed scorecard."""

from __future__ import annotations

from pathlib import Path

from evals.report import build_scorecard_markdown, inspect_case_comparison
from evals.runner import format_verbose_trace, run_eval_suite


def test_verbose_inspector_and_detailed_scorecard(tmp_path: Path):
    db = tmp_path / "demo.db"
    ungov = run_eval_suite(db, variant="ungoverned_v1")
    gov = run_eval_suite(db, variant="governed_v2")

    # 1. Verbose trace narration includes teaching_note, SQL lineage, and grader verdicts
    adv3 = next(t for t in gov if t.case_id == "ADV-03")
    verbose_txt = format_verbose_trace(adv3)
    assert "[GUARDRAIL BLOCKED]" in verbose_txt
    assert "Teaching Note:" in verbose_txt
    assert "Grader Verdicts:" in verbose_txt

    # 2. Single-case projector inspector shows both baseline and candidate side-by-side
    insp = inspect_case_comparison(ungov, gov, "GOV-01")
    assert "CASE INSPECTOR: GOV-01" in insp
    assert "BASELINE: ungoverned_v1 -> FAIL" in insp
    assert "CANDIDATE: governed_v2 -> PASS" in insp
    assert "Numeric Error:" in insp

    # 3. Detailed scorecard embeds collapsible <details> blocks
    md = build_scorecard_markdown(ungov, gov, detailed=True)
    assert "<details>" in md
    assert "Why this case matters:" in md
