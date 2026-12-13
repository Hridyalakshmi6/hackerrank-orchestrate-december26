# Decisions

- 2026-12-13: Follow AGENTS.md / problem statement as source of truth for output contract.
- 2026-12-13: Keep deterministic calculations in Python; LLM used only for rationale/creative wording grounded in computed facts.
- 2026-12-13: Do not hand-edit generated `output.csv`; fix code and rerun.
- 2026-12-13: Log all model calls to `code/cache/usage.jsonl` for usage_report.md.

## Open ambiguities (to resolve in Phase 2)
- Exact rounding conventions for metric values in `decision_metrics_json` (match sample patterns).
- When to include `spend_usd` / `qualifying_outcomes` extra fields (samples include them sometimes).
- How to compute `net_value` when `outcome_value_usd`/`incentive_cost_usd` are null but request text specifies signed contribution terms.
- How to select "relevant" rows for decision_metrics_json vs only funded rows (sample includes non-funded comparisons).
- A/B comparison `finding`/field granularity expected by evaluator.