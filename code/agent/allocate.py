from __future__ import annotations
from typing import Any


def _is_better_primary(a: dict, b: dict, objective: str) -> bool:
    # True if a better than b
    pa=a.get("primary",{}); pb=b.get("primary",{})
    va=pa.get("value"); vb=pb.get("value")
    sa=pa.get("status"); sb=pb.get("status")
    if sa!="confirmed" and sb=="confirmed":
        return False
    if sa=="confirmed" and sb!="confirmed":
        return True
    if va is None and vb is None:
        return False
    if va is None: return False
    if vb is None: return True
    if objective=="cost_per_outcome":
        if va != vb: return va < vb
    else:
        # net_value: rank by net contribution per dollar of observed spend when available
        sa_spend = float(a.get("spend_usd") or 0)
        sb_spend = float(b.get("spend_usd") or 0)
        ra = (va / sa_spend) if sa_spend > 0 else float("-inf")
        rb = (vb / sb_spend) if sb_spend > 0 else float("-inf")
        if ra != rb: return ra > rb
        if va != vb: return va > vb
    # tie-break: secondary better (lower if <=)
    seca=a.get("secondary",{}); secb=b.get("secondary",{})
    sva=seca.get("value"); svb=secb.get("value")
    if sva is not None and svb is not None and sva!=svb:
        op=seca.get("operator","<=")
        return sva < svb if op in ("<=","<") else sva > svb
    # tie-break: more qualifying outcomes
    qa=a.get("qualifying_outcomes") or 0; qb=b.get("qualifying_outcomes") or 0
    if qa!=qb: return qa>qb
    return (a.get("spend_usd") or 0) < (b.get("spend_usd") or 0)


def _limit_for_pair(ctx, scope_id: str, ad_id: str):
    # latest applicable ad limit by effective_on/reported_on <= as_of for scope+ad
    as_of=ctx["as_of"]
    lims=[l for l in ctx.get("ad_limits",[]) if l.get("scope_id")==scope_id and l.get("ad_id")==ad_id]
    lims=[l for l in lims if str(l.get("effective_on","")) <= str(as_of) or str(l.get("reported_on","")) <= str(as_of)]
    if not lims: return None
    lims.sort(key=lambda r:(str(r.get("effective_on")),str(r.get("reported_on")),str(r.get("limit_id"))))
    return lims[-1]


def allocate_budget(ctx: dict[str, Any], metrics: list[dict[str, Any]]) -> dict[str, Any]:
    req=ctx["request"]
    budget=float(req.get("budget_usd") or 0)
    objective=req.get("objective")
    as_of=ctx["as_of"]

    eligible_scope_ids={s["scope_id"] for s in ctx.get("eligible_scopes",[])}
    scope_caps={s["scope_id"]: s.get("max_spend_usd") for s in ctx.get("eligible_scopes",[])}

    # candidates: eligible scope, primary confirmed, secondary meets limit (true). exclude pending/unavailable secondary when limit exists.
    candidates=[]
    for m in metrics:
        sid=m["scope"]["scope_id"]; aid=m["ad_variant_id"]
        if sid not in eligible_scope_ids: 
            continue
        p=m.get("primary",{}); sec=m.get("secondary",{})
        if p.get("status")!="confirmed":
            continue
        if sec.get("limit") is not None:
            if sec.get("meets_limit") is not True:
                continue
        # ad limit check
        lim=_limit_for_pair(ctx,sid,aid)
        cap = scope_caps.get(sid)
        # determine max allocatable for this pair
        max_amt = budget
        if cap is not None:
            max_amt = min(max_amt, float(cap))
        if lim is not None:
            # if limit blocks (max_spend_usd 0) skip
            ml = lim.get("max_spend_usd")
            if ml is not None:
                max_amt = min(max_amt, float(ml))
            # remaining_capacity is units, not USD; ignore for USD objective except maybe cap; keep note elsewhere
        if max_amt <= 0:
            continue
        candidates.append({**m, "_max_pair_usd": max_amt, "_limit": lim})

    # sort best first
    candidates.sort(key=lambda x: (
        0 if x["primary"].get("status")=="confirmed" else 1,
        x["primary"].get("value") if objective=="cost_per_outcome" else -(x["primary"].get("value") or -10**9),
        0 if x.get("secondary",{}).get("meets_limit") is True else 1,
        -(x.get("qualifying_outcomes") or 0),
        x.get("ad_variant_id"), x.get("scope",{}).get("scope_id")
    ))
    # but python sort can't use custom cmp directly; use manual rank
    ranked=[]
    for c in candidates:
        placed=False
        for i,r in enumerate(ranked):
            if _is_better_primary(c,r,objective):
                ranked.insert(i,c); placed=True; break
        if not placed: ranked.append(c)

    allocations=[]
    remaining=round(budget+1e-12,2)
    spent_by_scope={}
    spent_by_pair={}
    for c in ranked:
        if remaining <= 0: break
        sid=c["scope"]["scope_id"]; aid=c["ad_variant_id"]
        scope_cap = scope_caps.get(sid)
        scope_left = float(scope_cap) if scope_cap is not None else remaining
        scope_left -= spent_by_scope.get(sid,0.0)
        pair_cap = c["_max_pair_usd"] - spent_by_pair.get((sid,aid),0.0)
        amt = min(remaining, scope_left, pair_cap)
        # don't allocate a tiny negative
        if amt <= 1e-9: continue
        # round to cents; prefer integers when clean
        amt = round(amt+1e-12,2)
        if abs(amt-round(amt))<1e-9: amt=float(int(round(amt)))
        if amt<=0: continue
        allocations.append({"ad_variant_id":aid,"scope":{"scope_id":sid},"allocation_usd": amt})
        spent_by_scope[sid]=spent_by_scope.get(sid,0.0)+amt
        spent_by_pair[(sid,aid)]=spent_by_pair.get((sid,aid),0.0)+amt
        remaining = round(remaining-amt+1e-12,2)

    # merge same pair allocations
    merged={}
    for a in allocations:
        k=(a["ad_variant_id"],a["scope"]["scope_id"])
        merged[k]=merged.get(k,0.0)+float(a["allocation_usd"])
    allocations=[{"ad_variant_id":k[0],"scope":{"scope_id":k[1]},"allocation_usd": (float(int(v)) if abs(v-round(v))<1e-9 else round(v,2))} for k,v in merged.items()]
    # preserve ranking/selection order (do not resort)

    spent_total=sum(float(a["allocation_usd"]) for a in allocations)
    unallocated = round(float(budget)-spent_total+1e-12,2)
    if abs(unallocated-round(unallocated))<1e-9: unallocated=float(int(round(unallocated)))
    if unallocated < 0 and unallocated > -1e-6: unallocated=0.0
    return {"allocations": allocations, "unallocated_budget_usd": unallocated}