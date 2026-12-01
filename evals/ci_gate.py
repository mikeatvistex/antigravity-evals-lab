"""CI quality gate enforcing 100% pass rate across all eval categories (Lab 3 Part B)."""

from __future__ import annotations

import argparse
import sys

from evals.runner import run_eval_suite


def check_quality_gate(
    db_path: str = "data/eval_sample.db",
    variant: str = "governed_v2",
) -> tuple[bool, list[str]]:
    traces = run_eval_suite(db_path=db_path, variant=variant)
    failures: list[str] = []

    for t in traces:
        if not t.overall_passed:
            reasons = "; ".join(f"{g.grader_name}: {g.rationale}" for g in t.grader_results if not g.passed)
            failures.append(f"{t.case_id} ({t.category}): {reasons}")

    raw_violations = sum(
        1 for t in traces for g in t.grader_results if g.grader_name == "no_raw_table" and not g.passed
    )
    if raw_violations > 0:
        failures.append(f"RAW_TABLE_OR_DDL_VIOLATIONS={raw_violations} (must be 0)")

    return len(failures) == 0, failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enforce AI eval CI quality gate.")
    parser.add_argument("--db", default="data/eval_sample.db")
    parser.add_argument("--variant", choices=("ungoverned_v1", "governed_v2"), default="governed_v2")
    args = parser.parse_args(argv)

    passed, failures = check_quality_gate(db_path=args.db, variant=args.variant)
    if passed:
        print(
            f"[CI GATE PASS] variant={args.variant} passed 100% of all 15 golden cases "
            f"with 0 raw-table/DDL violations."
        )
        return 0

    print(f"[CI GATE FAIL] variant={args.variant} failed {len(failures)} check(s):", file=sys.stderr)
    for item in failures[:6]:
        print(f"  - {item}", file=sys.stderr)
    if len(failures) > 6:
        print(f"  ... and {len(failures) - 6} more failure(s).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
