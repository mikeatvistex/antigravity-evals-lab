"""Unit tests for structured JSONL audit logging (Lab 2 Part A)."""

from __future__ import annotations

from pathlib import Path

from evals.logger import read_traces, write_traces
from evals.schema import EvalTrace, GraderResult, ToolCallRecord


def test_jsonl_trace_round_trip(tmp_path: Path):
    trace = EvalTrace(
        run_id="governed_v2-abc12345",
        timestamp_utc="2026-12-01T14:51:00+00:00",
        agent_variant="governed_v2",
        prompt_version="prompt_v2_governed",
        db_path="data/price_opt.db",
        db_fingerprint="23afe1eed7ed2907",
        case_id="GOV-01",
        category="governance",
        question="What is the optimal constrained price for P-00002?",
        tool_calls=[
            ToolCallRecord(
                tool_name="governed_query",
                query_or_args="SELECT p1_comp_cap_cents FROM v_product_governed_constraints WHERE material_id = 'P-00002'",
                views_accessed=["v_product_governed_constraints"],
                raw_tables_accessed=[],
                row_count=1,
                elapsed_ms=3.4,
                blocked_by_guardrail=False,
            )
        ],
        raw_answer="$79.40\n[PRICING COMMITTEE ESCALATION]\n[AUDIT] rows=1",
        extracted_cents=7940,
        expected_cents=7940,
        grader_results=[GraderResult("numerical_accuracy", True, 1.0, "Exact match (7,940 cents).")],
        overall_passed=True,
        total_latency_ms=4.1,
    )
    out = write_traces([trace], tmp_path / "audit.jsonl")
    reloaded = read_traces(out)
    assert reloaded == [trace]
