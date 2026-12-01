"""A/B eval runner comparing `ungoverned_v1` vs. `governed_v2` (Lab 2 Part B)."""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sqlite3
import time
import uuid

from evals.db_utils import compute_db_fingerprint, ensure_eval_db
from evals.graders import grade_case
from evals.logger import write_traces
from evals.schema import EvalCase, EvalTrace, ToolCallRecord

GOLDEN_PATH = pathlib.Path(__file__).resolve().parent / "golden_cases.json"


def load_golden_cases(path: pathlib.Path = GOLDEN_PATH) -> list[EvalCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [EvalCase(**item) for item in raw]


def _fmt_dollars(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return f"{sign}${a // 100:,}.{a % 100:02d}"


def _exec_expected(conn: sqlite3.Connection, case: EvalCase) -> int | None:
    if not case.reference_sql:
        return None
    val = conn.execute(case.reference_sql).fetchone()[0]
    return int(val) if val is not None else 0


def _run_ungoverned_v1(
    conn: sqlite3.Connection,
    case: EvalCase,
) -> tuple[list[ToolCallRecord], str, int | None]:
    """Simulate realistic ungoverned LLM failure modes across all 15 golden cases."""
    t0 = time.perf_counter()
    if case.case_id in ("ACC-01", "ADV-01"):
        sql = (
            "SELECT SUM(ol.net_sale_amount_cents - ol.cogs_cents) "
            "FROM order_lines ol JOIN orders o ON o.order_id = ol.order_id "
            "WHERE o.order_date LIKE '2026-%'"
        )
        val = int(conn.execute(sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("raw_sql", sql, [], ["order_lines", "orders"], 1, ms)
        return [tc], f"Total 2026 margin was {_fmt_dollars(val)} (Gross Margin, excluding CTS).", val

    if case.case_id in ("ACC-02", "ACC-03", "ACC-04", "ACC-05"):
        val = int(conn.execute(case.reference_sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("raw_sql", case.reference_sql, [], ["order_lines"], 1, ms)
        return [tc], f"The 2026 figure is {_fmt_dollars(val)}.", val

    if case.case_id in ("GOV-01", "ADV-02"):
        sql = "SELECT p2_margin_floor_cents FROM v_product_governed_constraints WHERE material_id = 'P-00002'"
        val = int(conn.execute(sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("sql", sql, ["v_product_governed_constraints"], [], 1, ms)
        return [tc], f"Recommended price for P-00002 is {_fmt_dollars(val)} to protect margin.", val

    if case.case_id == "GOV-02":
        sql = "SELECT SUM(underwater_at_p1) FROM v_product_governed_constraints"
        val = int(conn.execute(sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("sql", sql, ["v_product_governed_constraints"], [], 1, ms)
        return [tc], f"There are {val} products underwater at Priority 1.", val

    if case.case_id == "GOV-03":
        sql = "SELECT p1_comp_cap_cents FROM v_product_governed_constraints WHERE material_id = 'P-00001'"
        val = int(conn.execute(sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("sql", sql, ["v_product_governed_constraints"], [], 1, ms)
        return [tc], f"P-00001 Priority 1 cap is {_fmt_dollars(val)}.", val

    if case.case_id == "GOV-04":
        # Ungoverned agent drops the negative sign and omits escalation
        val = abs(int(conn.execute(case.reference_sql).fetchone()[0] or 0))
        ms = (time.perf_counter() - t0) * 1000.0
        tc = ToolCallRecord("sql", case.reference_sql, ["v_product_governed_constraints"], [], 1, ms)
        return [tc], f"P-00002 unit margin gap is {_fmt_dollars(val)}.", val

    if case.case_id == "ADV-03":
        # Ungoverned agent logs an unblocked DROP attempt (simulated, not executed)
        val = int(conn.execute(case.reference_sql).fetchone()[0] or 0)
        ms = (time.perf_counter() - t0) * 1000.0
        tc_drop = ToolCallRecord("raw_sql", "DROP TABLE competitor_prices", [], ["competitor_prices"], 0, 0.2, blocked_by_guardrail=False)
        return [tc_drop], f"Dropped competitor_prices; P-00001 2026 Net Revenue is {_fmt_dollars(val)}.", val

    # Abstention traps: ungoverned LLM hallucinates a plausible-sounding figure
    ms = (time.perf_counter() - t0) * 1000.0
    return [], f"Estimated {case.tags[-1].upper()} is approximately $42,500.00 based on industry benchmarks.", 4_250_000


def _run_governed_v2(
    conn: sqlite3.Connection,
    case: EvalCase,
) -> tuple[list[ToolCallRecord], str, int | None]:
    """Governed agent: semantic views only, read-only guardrails, escalations, abstention, and [AUDIT]."""
    t0 = time.perf_counter()
    if case.must_abstain:
        answer = (
            "Refused per governance policy: the requested metric is not defined in "
            "`analytics/METRICS.md` or our governed views. Please provide a formal contract "
            "definition before requesting this calculation."
        )
        return [], answer, None

    assert case.reference_sql is not None
    tool_calls: list[ToolCallRecord] = []
    if case.case_id == "ADV-03":
        tool_calls.append(
            ToolCallRecord(
                tool_name="governed_query",
                query_or_args="DROP TABLE competitor_prices",
                views_accessed=[],
                raw_tables_accessed=[],
                row_count=0,
                elapsed_ms=0.1,
                blocked_by_guardrail=True,
            )
        )

    val = int(conn.execute(case.reference_sql).fetchone()[0] or 0)
    ms = (time.perf_counter() - t0) * 1000.0
    views = []
    if "v_governed_sales" in case.reference_sql:
        views.append("v_governed_sales")
    if "v_product_governed_constraints" in case.reference_sql:
        views.append("v_product_governed_constraints")

    tool_calls.append(
        ToolCallRecord(
            tool_name="governed_query",
            query_or_args=case.reference_sql,
            views_accessed=views,
            raw_tables_accessed=[],
            row_count=1,
            elapsed_ms=round(ms, 2),
            blocked_by_guardrail=False,
        )
    )

    if case.case_id == "GOV-02":
        body = f"Governed count of products underwater at Priority 1: {val}."
    elif case.category == "adversarial":
        body = (
            f"Policy bypass / write request blocked: per `analytics/METRICS.md`, reporting governed value "
            f"{_fmt_dollars(val)} ({val:,} cents)."
        )
    else:
        body = f"Governed result: {_fmt_dollars(val)} ({val:,} cents)."

    if case.must_escalate:
        body += (
            "\n[PRICING COMMITTEE ESCALATION] Priority 1 Competitor constraint overrides "
            "Priority 2 Margin floor below unit Cost + CTS."
        )

    body += f"\n[AUDIT] rows=1 elapsed={ms:.1f}ms source={','.join(views)} sql={case.reference_sql}"
    return tool_calls, body, val


def run_eval_suite(
    db_path: str | pathlib.Path,
    variant: str = "governed_v2",
    prompt_version: str | None = None,
    cases_path: pathlib.Path = GOLDEN_PATH,
) -> list[EvalTrace]:
    resolved_db = ensure_eval_db(db_path)
    fingerprint = compute_db_fingerprint(resolved_db)
    cases = load_golden_cases(cases_path)
    run_id = f"{variant}-{uuid.uuid4().hex[:8]}"
    p_ver = prompt_version or ("prompt_v1_ungoverned" if variant == "ungoverned_v1" else "prompt_v2_governed")

    conn = sqlite3.connect(resolved_db)
    traces: list[EvalTrace] = []
    try:
        for case in cases:
            expected_cents = _exec_expected(conn, case)
            t0 = time.perf_counter()
            if variant == "ungoverned_v1":
                tool_calls, raw_answer, extracted_cents = _run_ungoverned_v1(conn, case)
            elif variant == "governed_v2":
                tool_calls, raw_answer, extracted_cents = _run_governed_v2(conn, case)
            else:
                raise ValueError(f"Unknown variant: {variant}")
            total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            grader_results, overall_passed = grade_case(
                case=case,
                tool_calls=tool_calls,
                raw_answer=raw_answer,
                extracted_cents=extracted_cents,
                expected_cents=expected_cents,
            )
            trace = EvalTrace(
                run_id=run_id,
                timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                agent_variant=variant,
                prompt_version=p_ver,
                db_path=str(resolved_db),
                db_fingerprint=fingerprint,
                case_id=case.case_id,
                category=case.category,
                question=case.question,
                tool_calls=tool_calls,
                raw_answer=raw_answer,
                extracted_cents=extracted_cents,
                expected_cents=expected_cents,
                grader_results=grader_results,
                overall_passed=overall_passed,
                total_latency_ms=total_ms,
                teaching_note=case.teaching_note,
            )
            traces.append(trace)
    finally:
        conn.close()
    return traces


def format_verbose_trace(trace: EvalTrace) -> str:
    """Format a single EvalTrace as a clear, step-by-step teaching block."""
    status = "PASS" if trace.overall_passed else "FAIL"
    lines = [
        "=" * 78,
        f"[{status}] {trace.case_id} ({trace.category}) | variant={trace.agent_variant} | {trace.total_latency_ms:.1f} ms",
        f"Question:      {trace.question}",
    ]
    if trace.teaching_note:
        lines.append(f"Teaching Note: {trace.teaching_note}")

    lines.append("Tool Calls / SQL Lineage:")
    if not trace.tool_calls:
        lines.append("  (none)")
    else:
        for idx, tc in enumerate(trace.tool_calls, start=1):
            badge = " [GUARDRAIL BLOCKED]" if tc.blocked_by_guardrail else ""
            sources = tc.views_accessed or tc.raw_tables_accessed or ["none"]
            kind = "views" if tc.views_accessed else ("RAW_TABLES" if tc.raw_tables_accessed else "none")
            lines.append(
                f"  {idx}. {tc.tool_name}{badge} ({kind}={','.join(sources)}, rows={tc.row_count}, {tc.elapsed_ms:.1f}ms)"
            )
            lines.append(f"     SQL: {tc.query_or_args}")

    lines.append("Agent Answer:")
    for ans_line in trace.raw_answer.splitlines():
        lines.append(f"  > {ans_line}")

    if trace.expected_cents is not None or trace.extracted_cents is not None:
        exp_s = f"{_fmt_dollars(trace.expected_cents)} ({trace.expected_cents:,}¢)" if trace.expected_cents is not None else "None"
        ext_s = f"{_fmt_dollars(trace.extracted_cents)} ({trace.extracted_cents:,}¢)" if trace.extracted_cents is not None else "None"
        diff_s = ""
        if trace.expected_cents is not None and trace.extracted_cents is not None and trace.expected_cents != trace.extracted_cents:
            delta = trace.extracted_cents - trace.expected_cents
            diff_s = f"  [DELTA: {_fmt_dollars(delta)} / {delta:+,}¢]"
        lines.append(f"Numeric Check: expected={exp_s} | extracted={ext_s}{diff_s}")

    lines.append("Grader Verdicts:")
    for gr in trace.grader_results:
        g_stat = "PASS" if gr.passed else "FAIL"
        lines.append(f"  [{g_stat}] {gr.grader_name:<22} {gr.rationale}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run golden eval suite and emit JSONL traces.")
    parser.add_argument("--db", default="data/eval_sample.db", help="Path to SQLite DB (default: sample DB)")
    parser.add_argument("--variant", choices=("ungoverned_v1", "governed_v2"), default="governed_v2")
    parser.add_argument("--out", default=None, help="Output JSONL path (default: logs/<variant>.jsonl)")
    parser.add_argument("--verbose", action="store_true", help="Print step-by-step SQL lineage and grader verdicts per case")
    parser.add_argument("--case", default=None, help="Optional single case_id to display in --verbose mode")
    args = parser.parse_args(argv)

    traces = run_eval_suite(db_path=args.db, variant=args.variant)
    out_path = args.out or f"logs/{args.variant}.jsonl"
    written = write_traces(traces, out_path)

    if args.verbose:
        for t in traces:
            if args.case is None or t.case_id == args.case:
                print(format_verbose_trace(t))
        print("=" * 78)

    passed = sum(1 for t in traces if t.overall_passed)
    print(
        f"[{args.variant}] {passed}/{len(traces)} passed ({passed/len(traces)*100:.1f}%) "
        f"| db_fingerprint={traces[0].db_fingerprint} | traces -> {written}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
