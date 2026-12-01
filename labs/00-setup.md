# Setup (Exercise 2: AI Evals, Logging & Transparency)

Allow 15 minutes. If you already completed Exercise 1 (`antigravity-pricing-lab`),
Antigravity 2.0 and Python / `uv` are already installed.

## 1. Clone and set up the environment

**Windows (PowerShell):**

```powershell
git clone https://github.com/mikeatvistex/antigravity-evals-lab
cd antigravity-evals-lab
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```

**WSL (bash with `uv`):**

```bash
git clone https://github.com/mikeatvistex/antigravity-evals-lab
cd antigravity-evals-lab
uv venv --python 3.12
uv pip install -r requirements.txt
uv run pytest -v
```

All 3 starter tests should pass.

## 2. Connect to Exercise 1's database (optional)

Every command in this lab accepts `--db <path>`:
- Point `--db` at your generated 1M-order database from Exercise 1 (e.g., `../antigravity-pricing-lab/data/price_opt.db`), **or**
- Omit `--db` (default `data/eval_sample.db`) to use the built-in self-contained Price Optimization sample database.

`evals.db_utils.ensure_eval_db` automatically ensures the governed semantic
views (`v_governed_sales`, `v_product_governed_constraints`) are installed
without altering your underlying tables.

## 3. Smoke test in Antigravity

Open `antigravity-evals-lab` in Antigravity 2.0 and ask an agent:

> Read `README.md`, `evals/golden_cases.json`, and `evals/schema.py`. In five
> bullet points, explain the four eval categories and what each `EvalTrace`
> records for auditability. Do not change any files.
