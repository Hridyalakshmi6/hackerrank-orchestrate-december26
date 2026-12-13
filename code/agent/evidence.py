from __future__ import annotations
from typing import Any

def collect_evidence_refs(ctx: dict, metrics: list[dict], allocations: list[dict], comparisons: list[dict], creative_recs: list[dict]) -> list[dict]:
    refs=[]; seen=set()
    def add(source_id, detail):
        if not source_id: return
        key=(str(source_id), str(detail))
        if key in seen: return
        seen.add(key); refs.append({"source_id": str(source_id), "detail": str(detail)})

    req=ctx["request"]
    lim_parts=[]
    if req.get("budget_usd") is not None:
        lim_parts.append(f"Budget ${int(req['budget_usd']) if float(req['budget_usd']).is_integer() else req['budget_usd']}")
    if req.get("secondary_limit_pct") is not None:
        op=req.get('secondary_operator') or '<='
        lim_parts.append(f"{req.get('secondary_metric')} {op} {req['secondary_limit_pct']}%")
    if req.get('as_of'):
        lim_parts.append(f"as_of {req['as_of']}")
    add(req['case_id'], "; ".join(lim_parts) or "request")

    # scopes mentioned
    scope_ids={a['scope']['scope_id'] for a in allocations}
    for m in metrics:
        scope_ids.add(m['scope']['scope_id'])
    scopes_by_id={s['scope_id']:s for s in ctx.get('scopes',[])}
    for sid in sorted(scope_ids):
        s=scopes_by_id.get(sid)
        if s:
            detail=f"Eligible placement in {s.get('region') or s.get('country')}" if int(s.get('eligible') or 0)==1 else f"Ineligible placement in {s.get('region') or s.get('country')}"
            if s.get('max_spend_usd') is not None: detail += f". Spend cap ${int(s['max_spend_usd']) if float(s['max_spend_usd']).is_integer() else s['max_spend_usd']}"
            add(sid, detail)

    # deliveries/outcome/secondary for metrics used
    # map delivery_id -> delivery
    del_by_id={d['delivery_id']:d for d in ctx.get('deliveries',[])}
    # index outcome/secondary by delivery
    out_by_del={}
    for o in ctx.get('outcomes',[]):
        out_by_del.setdefault(o['delivery_id'],[]).append(o)
    sec_by_del={}
    for s in ctx.get('secondary_reports',[]):
        sec_by_del.setdefault(s['delivery_id'],[]).append(s)

    # include metrics that are allocated or have confirmed/pending relevance
    for m in metrics:
        sid=m['scope']['scope_id']; aid=m['ad_variant_id']
        is_alloc = any(a['ad_variant_id']==aid and a['scope']['scope_id']==sid for a in allocations)
        p=m.get('primary',{}); sec=m.get('secondary',{})
        relevant = is_alloc or p.get('status') in ('confirmed','pending') or sec.get('status') in ('confirmed','pending')
        if not relevant: continue
        for did in m.get('delivery_ids',[]):
            d=del_by_id.get(did,{})
            # outcome report ref
            outs=out_by_del.get(did,[])
            # prefer matching success event
            req_evt=req.get('success_event')
            chosen=None
            for o in outs:
                if o.get('event')==req_evt and o.get('stage') in ('outcome','funnel'):
                    chosen=o
            if chosen is None and outs: chosen=outs[-1]
            if chosen:
                add(chosen['report_id'], f"{d.get('ad_id','ad')} in {scopes_by_id.get(d.get('scope_id'),{}).get('region','scope')} outcome {chosen.get('event')} count={chosen.get('count')} reported {chosen.get('reported_on')}")
            secs=sec_by_del.get(did,[])
            # prefer metric
            srep=None
            for s in secs:
                if s.get('metric')==req.get('secondary_metric'): srep=s
            if srep is None and secs: srep=secs[-1]
            if srep:
                if srep.get('numerator') is None:
                    add(srep['report_id'], f"{srep.get('metric')} pending; expected {srep.get('settles_on') or 'later'}")
                else:
                    add(srep['report_id'], f"{srep.get('metric')} {srep.get('numerator')}/{srep.get('denominator')} over {srep.get('window_days')} days")
            if d:
                add(did, f"{d.get('ad_id')} ran in {scopes_by_id.get(d.get('scope_id'),{}).get('region','scope')} on {d.get('delivery_date')} and spent ${d.get('spend_usd')}")

    # ad limits
    for lim in ctx.get('ad_limits',[]):
        if lim.get('scope_id') in scope_ids:
            add(lim['limit_id'], lim.get('reason') or 'ad limit')

    # comparisons / ab tests
    for comp in comparisons:
        if comp.get('comparison_id'):
            add(comp['comparison_id'], comp.get('finding','analyzed comparison'))

    # creative refs
    for cr in creative_recs:
        sid=cr.get('source_id')
        if sid: add(sid, cr.get('reference') or cr.get('element') or 'creative evidence')
        # also evidence refs might include this already
    return refs