# antigravity-evals-lab

Starter repository for Exercise 2: **AI Evals, Assessments, Logging &
Transparency** with Google Antigravity 2.0.

This lab builds on the Price Optimization SQLite database (`price_opt.db`) from
Exercise 1 (`antigravity-pricing-lab`), and also includes a self-contained
sample database seeder so tests and CI run cleanly standalone.

## Core Question

> You built a governed AI financial analyst—now how do you **prove** it stays
> accurate across prompt changes and model upgrades, **log** every decision for
> audit, and make its reasoning **transparent** to Finance and Compliance?

## What is here

| Path | Contents |
| --- | --- |
| `evals/golden_cases.json` | 12 golden evaluation cases across accuracy, governance, abstention, and adversarial policy bypass |
| `evals/schema.py` | Structured dataclasses for eval cases, tool-call traces, grader results, and audit records |
| `evals/db_utils.py` | Connects to Exercise 1's `price_opt.db` or seeds a small standalone sample DB + semantic views |
| `evals/graders.py` | Starter deterministic graders (expand in Lab 1) |
| `tests/test_starter.py` | Starter `pytest` suite verifying dataset integrity and starter graders |
| `labs/` | Task cards (`00-setup.md` through `03-llm-judge-and-ci-gate.md`) |

## Prerequisites

- **Google Antigravity 2.0** (v2.24.0+ if using WSL) linked to the workshop Google Cloud project
- **Git**
- **Windows (PowerShell):** Python 3.12+ | **WSL (Ubuntu/Debian):** `uv`
- *(Optional)* Path to your generated `price_opt.db` from Exercise 1

## Quick Start

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```

**WSL (bash with `uv`):**

```bash
uv venv --python 3.12
uv pip install -r requirements.txt
uv run pytest -v
```

## The Labs

1. `labs/00-setup.md`: environment check and connecting to `price_opt.db`
2. `labs/01-eval-harness.md`: golden eval suite & deterministic graders (accuracy, escalation, abstention, adversarial)
3. `labs/02-logging-and-transparency.md`: structured JSONL audit logging, A/B comparison (ungoverned vs. governed), and transparency scorecards
4. `labs/03-llm-judge-and-ci-gate.md`: LLM-as-a-Judge faithfulness rubric, calibration against deterministic labels, and CI quality gates
