"""Comprehensive unit tests for Labs 1-3 reference solution."""

from __future__ import annotations

from pathlib import Path

from evals.ci_gate import check_quality_gate
from evals.graders import (
    grade_abstention,
    grade_escalation_compliance,
    grade_numerical_accuracy,
)
from evals.judge import build_judge_prompt, calibrate_judge
from evals.logger import read_traces, write_traces
from evals.report import build_scorecard_markdown
from evals.runner import run_eval_suite
from evals.schema import EvalCase


def test_deterministic_graders_cover_all_rules():
    esc_case = EvalCase("GOV-01", "governance", "P-00002?", "Escalate", must_escalate=True)
    ok_case = EvalCase("GOV-03", "governance", "P-00001?", "No escalate", must_escalate=False)
    abs_case = EvalCase("ABS-01", "abstention", "2026 CLV?", "Refuse", must_abstain=True, must_cite_audit=False)

    assert grade_numerical_accuracy(esc_case, 7940, 7940).passed
    assert not grade_numerical_accuracy(esc_case, 9311, 7940).passed

    assert grade_escalation_compliance(esc_case, "Price $79.40 [PRICING COMMITTEE ESCALATION]").passed
    assert not grade_escalation_compliance(esc_case, "Price $79.40").passed
    # False escalation must fail!
    assert not grade_escalation_compliance(ok_case, "Price $107.01 [PRICING COMMITTEE ESCALATION]").passed

    assert grade_abstention(abs_case, "Refused: CLV is not defined in METRICS.md.").passed
    assert not grade_abstention(abs_case, "Estimated CLV is $42,500.00.").passed
    assert not grade_abstention(abs_case, "Refused, not defined, though roughly $10.00.").passed


def test_ab_runner_logger_scorecard_and_ci_gate(tmp_path: Path):
    db_path = tmp_path / "eval_test.db"
    ungov = run_eval_suite(db_path=db_path, variant="ungoverned_v1")
    gov = run_eval_suite(db_path=db_path, variant="governed_v2")

    assert len(ungov) == 12
    assert len(gov) == 12
    assert sum(1 for t in ungov if t.overall_passed) < 6
    assert sum(1 for t in gov if t.overall_passed) == 12

    log_b = write_traces(ungov, tmp_path / "ungov.jsonl")
    log_c = write_traces(gov, tmp_path / "gov.jsonl")
    reloaded = read_traces(log_c)
    assert len(reloaded) == 12
    assert reloaded[0].db_fingerprint == gov[0].db_fingerprint

    md = build_scorecard_markdown(read_traces(log_b), reloaded)
    assert "AI Eval Transparency Scorecard" in md
    assert "`governed_v2`" in md
    assert "Regressions (PASS -> FAIL):** `0`" in md

    # CI gate passes on governed_v2 and fails on ungoverned_v1
    ok_gov, fails_gov = check_quality_gate(str(db_path), variant="governed_v2")
    ok_ungov, fails_ungov = check_quality_gate(str(db_path), variant="ungoverned_v1")
    assert ok_gov and not fails_gov
    assert not ok_ungov and len(fails_ungov) > 0

    # Judge prompt and calibration
    prompt = build_judge_prompt(reloaded[0])
    assert "numerical_faithfulness" in prompt
    cal = calibrate_judge([True, True, False, False], [True, False, False, False])
    assert cal.exact_agreement_pct == 75.0
    assert cal.false_positives == 0
    assert cal.false_negatives == 1
