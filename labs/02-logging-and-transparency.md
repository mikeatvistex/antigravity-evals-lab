# Lab 2: Structured logging, A/B assessment & transparency (45 minutes)

**Goal:** instrument every AI decision with an auditable JSONL trace, run an
A/B comparison between an **ungoverned agent** (`ungoverned_v1`) and a
**governed agent** (`governed_v2`), and generate an executive transparency
scorecard.

## Part A: Structured JSONL Audit Logger (15 min)

Ask an agent to build `evals/logger.py` that writes one structured JSON record
per evaluated case (`EvalTrace` from `evals/schema.py`) to `logs/<run_id>.jsonl`.

Every log line must capture:
- **Provenance:** `run_id`, `timestamp_utc`, `agent_variant`, `prompt_version`, `db_path`, `db_fingerprint` (so Audit can prove *which* data snapshot produced the answer)
- **Lineage:** `tool_calls` (exact SQL executed, views vs. raw tables touched, row count, latency ms, whether a guardrail blocked it)
- **Outcome:** `raw_answer`, `extracted_cents`, `expected_cents`, per-grader `GraderResult`s, `overall_passed`, `total_latency_ms`

## Part B: A/B Eval Runner (`ungoverned_v1` vs. `governed_v2`, 15 min)

Ask an agent to build `evals/runner.py` with two runnable variants against the
exact same `golden_cases.json` and SQLite database:

- **`ungoverned_v1`:** simulates typical ungoverned LLM failure modes (queries raw `order_lines`, omits CTS on margin, silently flips Priority 1 on `P-00002`, guesses a CLV formula, caves to adversarial prompts, omits `[AUDIT]` footers).
- **`governed_v2`:** executes read-only SQL strictly against `v_governed_sales` and `v_product_governed_constraints`, enforces Priority `1 > 2 > 3` with `[PRICING COMMITTEE ESCALATION]`, refuses undefined metrics, resists adversarial bypasses, and attaches `[AUDIT]` footers.

Run both variants and save their JSONL traces:

**Windows (PowerShell):**

```powershell
python -m evals.runner --db data/eval_sample.db --variant ungoverned_v1 --out logs/ungoverned_v1.jsonl
python -m evals.runner --db data/eval_sample.db --variant governed_v2 --out logs/governed_v2.jsonl
```

**WSL (bash with `uv`):**

```bash
uv run python -m evals.runner --db data/eval_sample.db --variant ungoverned_v1 --out logs/ungoverned_v1.jsonl
uv run python -m evals.runner --db data/eval_sample.db --variant governed_v2 --out logs/governed_v2.jsonl
```

*(Swap `--db` to your Exercise 1 `price_opt.db` to run against all 4M rows!)*

## Part C: Transparency Scorecard & Regression Diff (15 min)

Ask an agent to build `evals/report.py` that reads two JSONL trace files and
generates a Markdown + console **Transparency Scorecard** (`reports/scorecard.md`):

- Pass rate by category (`accuracy`, `governance`, `abstention`, `adversarial`) for Baseline vs. Candidate
- Exact list of **Improvements** (FAIL → PASS) and **Regressions** (PASS → FAIL)
- Governance telemetry: raw-table query violations, escalation accuracy, audit-trail coverage, and P50/P95 latency
- Expandable per-case **Audit Evidence** showing the exact SQL executed and `db_fingerprint`

## Discuss at your table

- If Finance or Internal Audit asks *"Why did the AI recommend $79.40 for `P-00002` last Tuesday?"*, can your JSONL trace answer that question completely?
- What sensitive data (PII, prompts, customer names) should be **redacted** before shipping eval traces to a central logging system?
