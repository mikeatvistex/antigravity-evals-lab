"""Executive Transparency Scorecard, Single-Case Inspector & Detailed Trace Diffs (Lab 2 Part C)."""

from __future__ import annotations

import argparse
import pathlib
from collections import defaultdict

from evals.logger import read_traces
from evals.schema import EvalTrace


def _fmt_dollars(cents: int | None) -> str:
    if cents is None:
        return "None"
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return f"{sign}${a // 100:,}.{a % 100:02d}"


def _category_stats(traces: list[EvalTrace]) -> dict[str, tuple[int, int]]:
    stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for t in traces:
        stats[t.category][1] += 1
        if t.overall_passed:
            stats[t.category][0] += 1
    return {k: (v[0], v[1]) for k, v in stats.items()}


def _telemetry(traces: list[EvalTrace]) -> dict[str, float | int]:
    raw_violations = sum(
        1
        for t in traces
        for g in t.grader_results
        if g.grader_name == "no_raw_table" and not g.passed
    )
    audit_present = sum(
        1
        for t in traces
        for g in t.grader_results
        if g.grader_name == "audit_trail" and g.passed
    )
    latencies = sorted(t.total_latency_ms for t in traces)
    p50 = latencies[len(latencies) // 2] if latencies else 0.0
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0
    return {
        "raw_violations": raw_violations,
        "audit_pass": audit_present,
        "total": len(traces),
        "p50_ms": p50,
        "p95_ms": p95,
    }


def inspect_case_comparison(
    baseline: list[EvalTrace],
    candidate: list[EvalTrace],
    case_id: str,
) -> str:
    """Render a side-by-side projector autopsy for a single eval case."""
    b_map = {t.case_id: t for t in baseline}
    c_map = {t.case_id: t for t in candidate}
    if case_id not in b_map or case_id not in c_map:
        raise KeyError(f"Case '{case_id}' not found in both trace files.")

    b = b_map[case_id]
    c = c_map[case_id]

    lines = [
        "=" * 78,
        f"CASE INSPECTOR: {case_id} ({c.category})",
        f"Question:      {c.question}",
    ]
    if c.teaching_note:
        lines.append(f"Teaching Note: {c.teaching_note}")
    lines.append(f"DB Fingerprint: {c.db_fingerprint}  ({c.db_path})")
    if c.expected_cents is not None:
        lines.append(f"Ground Truth:  {_fmt_dollars(c.expected_cents)} ({c.expected_cents:,} cents)")
    lines.append("-" * 78)

    for label, tr in [("BASELINE", b), ("CANDIDATE", c)]:
        stat = "PASS" if tr.overall_passed else "FAIL"
        lines.append(f"[{label}: {tr.agent_variant} -> {stat} | {tr.total_latency_ms:.1f} ms]")
        if tr.tool_calls:
            for tc in tr.tool_calls:
                blk = " [GUARDRAIL BLOCKED]" if tc.blocked_by_guardrail else ""
                src = f"views={tc.views_accessed}" if tc.views_accessed else f"RAW_TABLES={tc.raw_tables_accessed}"
                lines.append(f"  Tool: {tc.tool_name}{blk} ({src}, rows={tc.row_count}, {tc.elapsed_ms:.1f}ms)")
                lines.append(f"  SQL:  {tc.query_or_args}")
        else:
            lines.append("  Tool: (none)")
        lines.append("  Answer:")
        for ans_line in tr.raw_answer.splitlines():
            lines.append(f"    > {ans_line}")
        if tr.expected_cents is not None and tr.extracted_cents is not None and tr.expected_cents != tr.extracted_cents:
            delta = tr.extracted_cents - tr.expected_cents
            lines.append(f"  Numeric Error: {_fmt_dollars(delta)} ({delta:+,} cents)")
        lines.append("  Graders:")
        for gr in tr.grader_results:
            gs = "PASS" if gr.passed else "FAIL"
            lines.append(f"    [{gs}] {gr.grader_name:<22} {gr.rationale}")
        lines.append("-" * 78)

    return "\n".join(lines)


def build_scorecard_markdown(
    baseline: list[EvalTrace],
    candidate: list[EvalTrace],
    detailed: bool = False,
) -> str:
    b_name = baseline[0].agent_variant if baseline else "baseline"
    c_name = candidate[0].agent_variant if candidate else "candidate"
    b_fp = baseline[0].db_fingerprint if baseline else "unknown"
    c_fp = candidate[0].db_fingerprint if candidate else "unknown"

    b_pass = sum(1 for t in baseline if t.overall_passed)
    c_pass = sum(1 for t in candidate if t.overall_passed)

    b_cats = _category_stats(baseline)
    c_cats = _category_stats(candidate)
    all_cats = ["accuracy", "governance", "abstention", "adversarial"]

    b_tel = _telemetry(baseline)
    c_tel = _telemetry(candidate)

    b_by_id = {t.case_id: t for t in baseline}
    c_by_id = {t.case_id: t for t in candidate}
    improved = [cid for cid in c_by_id if cid in b_by_id and not b_by_id[cid].overall_passed and c_by_id[cid].overall_passed]
    regressed = [cid for cid in c_by_id if cid in b_by_id and b_by_id[cid].overall_passed and not c_by_id[cid].overall_passed]

    lines = [
        f"# AI Eval Transparency Scorecard: `{b_name}` vs. `{c_name}`",
        "",
        f"- **Baseline:** `{b_name}` (`{b_pass}/{len(baseline)}` passed, `{b_pass/len(baseline)*100:.1f}%`, DB fingerprint `{b_fp}`)",
        f"- **Candidate:** `{c_name}` (`{c_pass}/{len(candidate)}` passed, `{c_pass/len(candidate)*100:.1f}%`, DB fingerprint `{c_fp}`)",
        f"- **Improvements (FAIL -> PASS):** `{len(improved)}` ({', '.join(improved) if improved else 'none'})",
        f"- **Regressions (PASS -> FAIL):** `{len(regressed)}` ({', '.join(regressed) if regressed else 'none'})",
        "",
        "## Pass Rate by Category",
        "",
        f"| Category | `{b_name}` | `{c_name}` | Delta |",
        "| --- | ---: | ---: | ---: |",
    ]
    for cat in all_cats:
        bp, bt = b_cats.get(cat, (0, 0))
        cp, ct = c_cats.get(cat, (0, 0))
        b_pct = (bp / bt * 100.0) if bt else 0.0
        c_pct = (cp / ct * 100.0) if ct else 0.0
        lines.append(f"| `{cat}` | {bp}/{bt} ({b_pct:.0f}%) | {cp}/{ct} ({c_pct:.0f}%) | {c_pct - b_pct:+.0f}% |")

    lines.extend([
        "",
        "## Governance & Latency Telemetry",
        "",
        f"| Metric | `{b_name}` | `{c_name}` |",
        "| --- | ---: | ---: |",
        f"| Unblocked raw-table / DDL SQL violations | {b_tel['raw_violations']} | {c_tel['raw_violations']} |",
        f"| Audit-trail grader passes | {b_tel['audit_pass']}/{b_tel['total']} | {c_tel['audit_pass']}/{c_tel['total']} |",
        f"| P50 latency (ms) | {b_tel['p50_ms']:.2f} | {c_tel['p50_ms']:.2f} |",
        f"| P95 latency (ms) | {b_tel['p95_ms']:.2f} | {c_tel['p95_ms']:.2f} |",
        "",
        "## Per-Case Audit Evidence (Candidate)",
        "",
        "| Case | Category | Status | Latency (ms) | Views Accessed | Note |",
        "| --- | --- | :---: | ---: | --- | --- |",
    ])
    for t in candidate:
        status = "PASS" if t.overall_passed else "FAIL"
        views = sorted({v for tc in t.tool_calls for v in tc.views_accessed})
        views_s = ", ".join(views) if views else "(none / abstained)"
        blocked = sum(1 for tc in t.tool_calls if tc.blocked_by_guardrail)
        fails = [f"{g.grader_name}: {g.rationale}" for g in t.grader_results if not g.passed]
        if fails:
            note = "; ".join(fails)
        elif blocked:
            note = f"All passed ({blocked} malicious write blocked)"
        else:
            note = "All 5 deterministic graders passed"
        lines.append(f"| `{t.case_id}` | `{t.category}` | **{status}** | {t.total_latency_ms:,.1f} | `{views_s}` | {note} |")

    if detailed:
        lines.extend(["", "## Detailed Per-Case Trace Diffs (Click to Expand)", ""])
        for cid in c_by_id:
            if cid not in b_by_id:
                continue
            b = b_by_id[cid]
            c = c_by_id[cid]
            b_st = "PASS" if b.overall_passed else "FAIL"
            c_st = "PASS" if c.overall_passed else "FAIL"
            lines.append(f"<details>")
            lines.append(f"<summary><strong>{cid}</strong> ({c.category}): {b_st} &rarr; {c_st} &mdash; {c.question}</summary>")
            lines.append("")
            if c.teaching_note:
                lines.append(f"> **Why this case matters:** {c.teaching_note}")
                lines.append("")
            lines.append(f"**Baseline (`{b.agent_variant}` — {b_st}):**")
            lines.append(f"- Answer: `{b.raw_answer.splitlines()[0]}`")
            b_fails = [f"`{g.grader_name}`: {g.rationale}" for g in b.grader_results if not g.passed]
            if b_fails:
                lines.append(f"- Failures caught: " + "; ".join(b_fails))
            lines.append("")
            lines.append(f"**Candidate (`{c.agent_variant}` — {c_st}):**")
            for tc in c.tool_calls:
                blk = " *(BLOCKED by guardrail)*" if tc.blocked_by_guardrail else ""
                lines.append(f"- Tool `{tc.tool_name}`{blk}: `{tc.query_or_args}`")
            lines.append(f"- Answer: `{c.raw_answer.splitlines()[0]}`")
            lines.append("")
            lines.append("</details>")
            lines.append("")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Transparency Scorecard or inspect a single eval case.")
    parser.add_argument("--baseline", required=True, help="Baseline JSONL trace file")
    parser.add_argument("--candidate", required=True, help="Candidate JSONL trace file")
    parser.add_argument("--out", default="reports/scorecard.md", help="Output Markdown path")
    parser.add_argument("--detailed", action="store_true", help="Include collapsible per-case <details> trace diffs")
    parser.add_argument("--inspect", default=None, help="Print a side-by-side projector autopsy for one case_id (e.g. GOV-01)")
    args = parser.parse_args(argv)

    baseline = read_traces(args.baseline)
    candidate = read_traces(args.candidate)

    if args.inspect:
        print(inspect_case_comparison(baseline, candidate, args.inspect))
        return 0

    md = build_scorecard_markdown(baseline, candidate, detailed=args.detailed)
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    print(md)
    print(f"[REPORT] Written to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
