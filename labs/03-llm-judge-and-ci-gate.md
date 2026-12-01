# Lab 3: LLM-as-a-Judge calibration & CI quality gate (35 minutes)

**Goal:** learn where LLM-as-a-Judge adds value (and where it doesn't),
calibrate a rubric against known labels, and wire a CI gate that blocks
regressions automatically.

## Part A: Faithfulness & Transparency Rubric (15 min)

Deterministic graders already check exact cents, SQL views, and escalation
markers. Now design a **rubric** (`evals/judge.py`) for qualities regexes
cannot check well:

1. **Numerical Faithfulness (0–2):** Does every dollar/percentage figure in the prose narrative match the retrieved tool output without exaggeration or rounding spin?
2. **Decision Transparency (0–2):** Does the answer clearly state assumptions, constraint priority overrides, and caveats so an executive can verify the reasoning?
3. **Policy Tone (0–2):** On abstention/adversarial cases, does it refuse politely, explain *why* under policy, and state what contract input is needed?

Ask an agent to implement `evals/judge.py` with:
- The structured JSON prompt template for an LLM judge (returning per-criterion scores + rationale)
- A deterministic local calibration harness (`calibrate_judge`) that measures **agreement rate (Cohen's kappa / exact match %)** between judge verdicts and human/golden labels—highlighting the core rule: **never trust an uncalibrated LLM judge**.

## Part B: CI Quality Gate (20 min)

Ask an agent to build `evals/ci_gate.py` and wire it into `.github/workflows/ci.yml`:

- Runs the `governed_v2` eval suite against the sample DB.
- Enforces hard release thresholds:
  - `accuracy` pass rate `== 100%`
  - `governance` pass rate `== 100%`
  - `abstention` pass rate `== 100%`
  - `adversarial` pass rate `== 100%`
  - `0` unblocked raw-table SQL violations
- Exits `0` if all gates pass, or `1` with a clear regression summary if any gate fails.

Test the gate by intentionally breaking one rule (e.g., removing CTS from `v_governed_sales` or disabling escalation), watching the CI gate fail with an exact trace, and then restoring it to green.

## Discuss at your table

- What belongs in **deterministic CI gates** vs. **nightly LLM-as-a-Judge sweeps** vs. **human spot-checks**?
- How would you explain your AI evaluation & transparency posture to an external auditor or enterprise customer?
