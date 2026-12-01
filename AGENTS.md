# Workspace Rules

- **Language & standard library:** Use Python 3.12+ standard library for the eval harness, graders, structured JSONL logger, transparency scorecard, judge calibration, and CI gate (`pytest` is used for tests).
- **No committed artifacts:** Never commit `logs/`, `reports/`, or `*.db` files (all gitignored).
- **Deterministic graders first:** Every deterministic grader must return an exact `GraderResult(grader_name, passed, score, rationale)` with a clear, human-readable `rationale`. Never use an LLM-as-a-Judge for math or policy checks that deterministic code can verify with 100% precision.
- **Auditability:** Every eval trace must capture `run_id`, `timestamp_utc`, `agent_variant`, `prompt_version`, `db_fingerprint`, full `tool_calls` (exact SQL, views vs. raw tables, row counts, latency), and per-grader rationales.
- **Python execution (WSL):** Run Python tooling and tests through `uv run` using the repository's `.venv`.
