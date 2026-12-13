from __future__ import annotations
import json
from typing import Any

def _json_cell(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

def _fmt_num(v):
    if v is None: return None
    if isinstance(v, float):
        if abs(v-round(v)) < 1e-9: return int(round(v))
        # trim
        s=f"{v:.4f}".rstrip('0').rstrip('.')
        if '.' in s:
            # preserve reasonable precision
            return float(s)
        return int(s)
    return v

def normalize_metric_entry(m: dict[str, Any]) -> dict[str, Any]:
    # keep required structure; include extra fields if present (spend_usd/qualifying_outcomes) as samples sometimes do
    out = {
        "ad_variant_id": m["ad_variant_id"],
        "scope": {"scope_id": m["scope"]["scope_id"]},
    }
    if "spend_usd" in m and m["spend_usd"] is not None:
        # include when helpful; match sample style (numbers)
        sv = m["spend_usd"]
        out["spend_usd"] = _fmt_num(float(sv))
    if "qualifying_outcomes" in m and m["qualifying_outcomes"] is not None:
        out["qualifying_outcomes"] = int(m["qualifying_outcomes"])
    p=m["primary"]
    out["primary"] = {"name":p.get("name"),"value":_fmt_num(p.get("value")) if p.get("value") is not None else None,"unit":p.get("unit","USD"),"status":p.get("status")}
    s=m["secondary"]
    sec={"name":s.get("name"),"value":_fmt_num(s.get("value")) if s.get("value") is not None else None,"unit":s.get("unit","percent"),"status":s.get("status")}
    # include operator/limit/meets_limit
    sec["operator"]=s.get("operator")
    sec["limit"]=_fmt_num(s.get("limit")) if s.get("limit") is not None else None
    sec["meets_limit"]=s.get("meets_limit")
    out["secondary"]=sec
    return out

def normalize_allocation(a: dict[str, Any]) -> dict[str, Any]:
    return {
        "ad_variant_id": a["ad_variant_id"],
        "scope": {"scope_id": a["scope"]["scope_id"]},
        "allocation_usd": _fmt_num(float(a["allocation_usd"])),
    }

def compose_row(ctx: dict, metrics: list[dict], alloc: dict, comparisons: list[dict], creative: list[dict], evidence: list[dict]) -> dict[str,str]:
    req=ctx["request"]
    decision_metrics=[normalize_metric_entry(m) for m in metrics]
    allocations=[normalize_allocation(a) for a in alloc.get("allocations",[])]
    rationale = build_rationale(ctx, metrics, alloc, comparisons, creative)
    return {
        "case_id": req["case_id"],
        "allocations_json": _json_cell(allocations),
        "unallocated_budget_usd": str(_fmt_num(alloc.get("unallocated_budget_usd",0))),
        "decision_metrics_json": _json_cell(decision_metrics),
        "creative_recommendations_json": _json_cell(creative),
        "comparisons_json": _json_cell(comparisons),
        "evidence_refs_json": _json_cell(evidence),
        "rationale": rationale,
    }

def build_rationale(ctx, metrics, alloc, comparisons, creative) -> str:
    req=ctx["request"]
    allocations=alloc.get("allocations",[])
    budget=req.get("budget_usd")
    objective=req.get("objective")
    parts=[]
    if not allocations:
        parts.append(f"No eligible confirmed-safe allocation at as_of {req.get('as_of')}; left ${_fmt_num(alloc.get('unallocated_budget_usd',budget))} unallocated.")
    else:
        # summarize allocations
        bits=[]
        for a in allocations:
            sid=a['scope']['scope_id']; aid=a['ad_variant_id']; amt=a['allocation_usd']
            bits.append(f"{aid} in {sid} ${_fmt_num(amt)}")
        parts.append("Allocate " + ", ".join(bits) + ".")
        unalloc=alloc.get('unallocated_budget_usd',0)
        if float(unalloc) > 0:
            parts.append(f"Leave ${_fmt_num(unalloc)} unallocated.")
    # mention secondary constraint
    if req.get('secondary_metric'):
        parts.append(f"Respects {req.get('secondary_metric')} {req.get('secondary_operator')} { _fmt_num(req.get('secondary_limit_pct')) }% using evidence <= {req.get('as_of')}.")
    if comparisons:
        parts.append("Includes comparison evidence.")
    if creative:
        parts.append("Includes creative recommendation.")
    # keep short
    return " ".join(parts)[:900]