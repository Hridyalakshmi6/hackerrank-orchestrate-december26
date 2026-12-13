# Handover

## Current state
- Setup/docs/log in place. DB inspected and data dictionary drafted.
- Deterministic scaffold exists (`code/agent/*`, `code/main.py`) and can generate sample rows to `code/cache/sample_generated.csv`.
- Sample comparison shows most allocations/metrics align, but objective handling and ordering need fixes.

## How to run
- `.venv\Scripts\activate`
- `pip install -r code/requirements.txt`
- `$env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python code/main.py --requests dataset/sample_marketing_requests.csv --out code/cache/sample_generated.csv`

## Key risks/gaps
- `GEMINI_API_KEY` missing in local `.env` (blocks LLM/media).
- `max_confirmed_outcomes` objective currently mis-modeled as net_value in code.
- Need full 500-row root `output.csv`, evaluator (`code/evaluation/evaluation.md`), usage report, README, and packaging.

## Next concrete step
Fix `code/agent/metrics.py` + `allocate.py` for objective semantics/ordering, then add pytest cases against sample cases.