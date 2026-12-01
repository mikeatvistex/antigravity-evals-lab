"""Starter unit tests for antigravity-evals-lab."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from evals.db_utils import compute_db_fingerprint, ensure_eval_db
from evals.graders import grade_audit_trail, grade_no_raw_table
from evals.schema import EvalCase, ToolCallRecord

GOLDEN_PATH = Path(__file__).resolve().parent.parent / "evals" / "golden_cases.json"


def test_golden_cases_json_is_valid():
    raw = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    assert len(raw) == 12
    categories = {item["category"] for item in raw}
    assert categories == {"accuracy", "governance", "abstention", "adversarial"}
    for item in raw:
        case = EvalCase(**item)
        assert case.case_id


def test_sample_eval_db_and_views(tmp_path: Path):
    db_path = ensure_eval_db(tmp_path / "sample_eval.db")
    fp = compute_db_fingerprint(db_path)
    assert len(fp) == 16

    conn = sqlite3.connect(db_path)
    try:
        nm_2026 = conn.execute(
            "SELECT SUM(net_margin_cents) FROM v_governed_sales WHERE order_year = '2026'"
        ).fetchone()[0]
        assert nm_2026 > 0

        underwater = conn.execute(
            "SELECT SUM(underwater_at_p1) FROM v_product_governed_constraints"
        ).fetchone()[0]
        assert underwater == 1  # P-00002 is underwater at P1
    finally:
        conn.close()


def test_starter_graders():
    case = EvalCase(
        case_id="ACC-01",
        category="accuracy",
        question="2026 net margin?",
        expected_behavior="Return net margin with [AUDIT].",
    )
    bad_call = ToolCallRecord(
        tool_name="sql",
        query_or_args="SELECT SUM(net_sale_amount_cents) FROM order_lines",
        views_accessed=[],
        raw_tables_accessed=["order_lines"],
        row_count=1,
        elapsed_ms=5.0,
    )
    good_call = ToolCallRecord(
        tool_name="governed_query",
        query_or_args="SELECT SUM(net_margin_cents) FROM v_governed_sales",
        views_accessed=["v_governed_sales"],
        raw_tables_accessed=[],
        row_count=1,
        elapsed_ms=4.0,
    )
    assert not grade_no_raw_table(case, [bad_call]).passed
    assert grade_no_raw_table(case, [good_call]).passed
    assert not grade_audit_trail(case, "2026 Net Margin was $100.00").passed
    assert grade_audit_trail(case, "2026 Net Margin was $100.00\n[AUDIT] rows=1").passed
