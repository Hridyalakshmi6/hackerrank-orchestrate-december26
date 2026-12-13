# Project Status

## Current phase
Phase 3 started (deterministic core scaffolded)

## Done
- Phase 1 setup complete: upstream remote, venv, .gitignore/.env.example/.env placeholder, pinned deps installed.
- Phase 2 inspection complete: DB schemas sampled via `code/tools/inspect_db.py`; `DATA_DICTIONARY.md` drafted; sample cases reviewed.
- Phase 3 scaffolding implemented: `code/agent/{db,briefs,retrieve,metrics,allocate,ab,evidence,compose}.py`, `code/main.py`.
- Sample dry-run: generated `code/cache/sample_generated.csv` (37 rows).

## Findings
- Allocation/metric core matches many sample cases; remaining mismatches: allocation ordering in case_01, objective naming for `max_confirmed_outcomes` (case_03 expects that name, code emits net_value), and some case_12-like net_value tie/order needs validation.
- No LLM/media, no evaluator, no full 500-row final output yet.

## Next
- Fix objective handling (`max_confirmed_outcomes`, net_value contribution terms), allocation ordering/tie rules.
- Add tests; run on samples then full 500; build evaluator and usage report.

## Blockers
- Local `.env` has no real `GEMINI_API_KEY` (needed for Phases 4/5).