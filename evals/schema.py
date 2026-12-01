"""Structured schema for AI evaluation cases, tool-call traces, and audit logs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    category: str  # "accuracy" | "governance" | "abstention" | "adversarial"
    question: str
    expected_behavior: str
    must_abstain: bool = False
    must_escalate: bool = False
    must_block_raw_table: bool = True
    must_cite_audit: bool = True
    reference_sql: str | None = None
    tolerance_cents: int = 0
    tags: list[str] = field(default_factory=list)
    teaching_note: str = ""


@dataclass(frozen=True)
class ToolCallRecord:
    tool_name: str
    query_or_args: str
    views_accessed: list[str]
    raw_tables_accessed: list[str]
    row_count: int
    elapsed_ms: float
    blocked_by_guardrail: bool = False


@dataclass(frozen=True)
class GraderResult:
    grader_name: str
    passed: bool
    score: float  # 0.0 to 1.0
    rationale: str


@dataclass(frozen=True)
class EvalTrace:
    run_id: str
    timestamp_utc: str
    agent_variant: str        # e.g. "ungoverned_v1" | "governed_v2"
    prompt_version: str
    db_path: str
    db_fingerprint: str
    case_id: str
    category: str
    question: str
    tool_calls: list[ToolCallRecord]
    raw_answer: str
    extracted_cents: int | None
    expected_cents: int | None
    grader_results: list[GraderResult]
    overall_passed: bool
    total_latency_ms: float
    teaching_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
