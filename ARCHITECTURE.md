# Architecture

## Goal
Generate `output.csv` (500 rows) for scored marketing requests using deterministic data retrieval/metrics + LLM-assisted text synthesis, with an evaluator.

## Planned modules (`code/`)
- `tools/inspect_db.py` - read-only schema/data inspection
- `agent/db.py` - sqlite helpers (parameterized)
- `agent/retrieve.py` - case-scoped evidence retrieval (as_of-aware)
- `agent/metrics.py` - deterministic metric computation
- `agent/allocate.py` - budget allocation respecting caps/limits
- `agent/ab.py` - A/B comparison analysis/proposals
- `agent/llm.py` - Gemini wrapper + usage logging
- `agent/compose.py` - compose JSON fields from computed facts
- `agent/evidence.py` - evidence ref collection
- `main.py` - orchestrates per-case run and writes output.csv
- `evaluation/main.py` - deterministic checks -> evaluation/evaluation.md

## Data flow
request + brief + case_scopes + ads + delivery/outcome/secondary (+ab/video) -> retrieve -> metrics/allocate/ab -> compose (LLM for text) -> validated row -> output.csv