from __future__ import annotations
import csv, json, argparse
from pathlib import Path
from agent.retrieve import retrieve_case, load_requests
from agent.metrics import build_ad_scope_metrics
from agent.allocate import allocate_budget
from agent.ab import build_comparisons
from agent.evidence import collect_evidence_refs
from agent.compose import compose_row

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset"
DEFAULT_OUT = ROOT / "output.csv"

HEADER = ["case_id","allocations_json","unallocated_budget_usd","decision_metrics_json","creative_recommendations_json","comparisons_json","evidence_refs_json","rationale"]


def solve_case(case_id: str, requests_path: Path) -> dict[str,str]:
    ctx = retrieve_case(case_id, requests_path)
    metrics = build_ad_scope_metrics(ctx)
    alloc = allocate_budget(ctx, metrics)
    comparisons = build_comparisons(ctx, metrics)
    creative = []  # Phase 4 placeholder; keep schema-valid
    evidence = collect_evidence_refs(ctx, metrics, alloc.get("allocations",[]), comparisons, creative)
    return compose_row(ctx, metrics, alloc, comparisons, creative, evidence)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default=str(DATASET/"marketing_requests.csv"))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--cases", default="")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    requests_path = Path(args.requests)
    reqs = load_requests(requests_path)
    case_ids = [r["case_id"] for r in reqs]
    if args.cases:
        wanted = {c.strip() for c in args.cases.split(",") if c.strip()}
        case_ids = [c for c in case_ids if c in wanted]
    if args.limit and args.limit>0:
        case_ids = case_ids[:args.limit]

    out_path = Path(args.out)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader()
        for i,cid in enumerate(case_ids,1):
            row = solve_case(cid, requests_path)
            w.writerow(row)
            if i % 50 == 0:
                print(f"{i}/{len(case_ids)}")

    print(f"wrote {len(case_ids)} rows -> {out_path}")

if __name__ == "__main__":
    main()