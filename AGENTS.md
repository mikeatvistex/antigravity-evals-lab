# Workspace Rules

- **Language & standard library:** Use Python 3.12+ standard library for the eval harness, JSONL trace logger, transparency scorecard, judge rubric, and CI gate (`pytest` for tests).
- **No committed artifacts:** Never commit `logs/`, `reports/`, or `*.db` files (all gitignored).
- **Deterministic graders first:** Always grade exact numerical accuracy, SQL view compliance, escalation flags, and abstention with deterministic Python graders before invoking an LLM-as-a-Judge.
- **Auditability:** Every eval trace must record `run_id`, `timestamp_utc`, `agent_variant`, `prompt_version`, `db_fingerprint`, full `tool_calls` (exact SQL, views vs. raw tables, row counts, latency), and per-grader rationales.
- **Python execution (WSL):** Run Python tooling and tests through `uv run` using the repo's `.venv`.
