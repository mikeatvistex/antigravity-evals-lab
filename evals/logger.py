"""Structured JSONL audit trace logger (Lab 2 Part A)."""

from __future__ import annotations

import json
import pathlib

from evals.schema import EvalTrace, GraderResult, ToolCallRecord


def write_traces(traces: list[EvalTrace], out_path: str | pathlib.Path) -> pathlib.Path:
    """Write one structured EvalTrace JSON object per line (JSONL)."""
    path = pathlib.Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for trace in traces:
            fh.write(json.dumps(trace.to_dict(), ensure_ascii=False) + "\n")
    return path


def read_traces(log_path: str | pathlib.Path) -> list[EvalTrace]:
    """Read structured EvalTrace records back from a JSONL audit log."""
    path = pathlib.Path(log_path)
    traces: list[EvalTrace] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            traces.append(
                EvalTrace(
                    run_id=obj["run_id"],
                    timestamp_utc=obj["timestamp_utc"],
                    agent_variant=obj["agent_variant"],
                    prompt_version=obj["prompt_version"],
                    db_path=obj["db_path"],
                    db_fingerprint=obj["db_fingerprint"],
                    case_id=obj["case_id"],
                    category=obj["category"],
                    question=obj["question"],
                    tool_calls=[ToolCallRecord(**tc) for tc in obj["tool_calls"]],
                    raw_answer=obj["raw_answer"],
                    extracted_cents=obj["extracted_cents"],
                    expected_cents=obj["expected_cents"],
                    grader_results=[GraderResult(**gr) for gr in obj["grader_results"]],
                    overall_passed=bool(obj["overall_passed"]),
                    total_latency_ms=float(obj["total_latency_ms"]),
                    teaching_note=obj.get("teaching_note", ""),
                )
            )
    return traces
