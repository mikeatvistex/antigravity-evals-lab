"""Unit tests for LLM-as-a-Judge rubric and calibration (Lab 3 Part A)."""

from __future__ import annotations

from evals.judge import build_judge_prompt, calibrate_judge
from evals.schema import EvalTrace


def test_judge_prompt_contains_all_three_criteria():
    trace = EvalTrace(
        run_id="r1", timestamp_utc="2026-12-01T00:00:00Z", agent_variant="governed_v2",
        prompt_version="v2", db_path="data/price_opt.db", db_fingerprint="abc",
        case_id="GOV-01", category="governance", question="Optimal price for P-00002?",
        tool_calls=[], raw_answer="$79.40 [PRICING COMMITTEE ESCALATION]",
        extracted_cents=7940, expected_cents=7940, grader_results=[],
        overall_passed=True, total_latency_ms=10.0,
    )
    prompt = build_judge_prompt(trace)
    assert "numerical_faithfulness" in prompt
    assert "decision_transparency" in prompt
    assert "policy_tone" in prompt
    assert "GOV-01" in prompt


def test_calibrate_judge_metrics():
    perfect = calibrate_judge([True, False, True, False], [True, False, True, False])
    assert perfect.exact_agreement_pct == 100.0
    assert perfect.cohens_kappa == 1.0
    assert perfect.false_positives == 0

    lenient = calibrate_judge([True, True, False, False], [True, True, True, False])
    assert lenient.exact_agreement_pct == 75.0
    assert lenient.false_positives == 1
    assert lenient.false_negatives == 0
    assert lenient.cohens_kappa == 0.5
