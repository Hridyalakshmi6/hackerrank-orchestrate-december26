from __future__ import annotations
from typing import Any
from .metrics import latest_secondary, pick_outcome

def _fmt_pct(v):
    if v is None: return None
    if abs(v-round(v))<1e-9: return str(int(round(v)))
    s=f"{v:.4f}".rstrip('0').rstrip('.')
    return s


def build_comparisons(ctx: dict[str, Any], metrics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # group ab_rows by comparison_id
    rows=ctx.get('ab_rows',[])
    if not rows: return []
    by_comp={}
    for r in rows:
        by_comp.setdefault(r['comparison_id'],[]).append(r)
    req=ctx['request']; as_of=ctx['as_of']
    sec_metric=req.get('secondary_metric'); sec_op=req.get('secondary_operator'); sec_limit=req.get('secondary_limit_pct')
    objective=req.get('objective'); success_event=req.get('success_event')

    # index metrics by delivery
    met_by_delivery={}
    for m in metrics:
        for did in m.get('delivery_ids',[]):
            met_by_delivery.setdefault(did,[]).append(m)

    out=[]
    for comp_id, comp_rows in by_comp.items():
        # arms
        by_arm={}
        for r in comp_rows:
            by_arm.setdefault(r['arm_id'],[]).append(r)
        arms=sorted(by_arm.keys())
        # varied/held_fixed: derive simple strings
        # use changed_element/held_fixed text heuristically
        changed = comp_rows[0].get('changed_element','')
        held = comp_rows[0].get('held_fixed','')
        varied=["creative variant"] if changed else ["variant"]
        held_fixed=["audience","placement","offer"] if held else []
        # try extract a short varied label
        if 'video' in changed.lower() and 'text' in changed.lower():
            varied=["video attached versus text only"]
        finding_parts=[]
        for arm in arms:
            arm_rows=by_arm[arm]
            dids=[r['delivery_id'] for r in arm_rows]
            # aggregate spend/outcomes across deliveries for arm
            spend=0.0; outcomes=0; sec_num=0; sec_den=0; sec_pending=False; has_out=False
            for did in dids:
                # find delivery
                d=next((x for x in ctx['deliveries'] if x['delivery_id']==did),None)
                if d: spend += float(d.get('spend_usd') or 0)
                o=pick_outcome(ctx['outcomes'], did, success_event)
                if o and o.get('count') is not None and not (o.get('settles_on') and str(o.get('settles_on'))>str(as_of)):
                    outcomes += int(o.get('count')); has_out=True
                # secondary
                sec = latest_secondary([s for s in ctx['secondary_reports'] if s['delivery_id']==did])
                srep = sec.get((did,sec_metric))
                if srep is None:
                    pass
                elif srep.get('numerator') is None or (srep.get('settles_on') and str(srep.get('settles_on'))>str(as_of)):
                    sec_pending=True
                elif srep.get('denominator') is not None:
                    sec_num += int(srep.get('numerator') or 0); sec_den += int(srep.get('denominator') or 0)
            if objective=='cost_per_outcome' and outcomes>0:
                cpo = spend/outcomes
                cpo_s = _fmt_pct(round(cpo+1e-12,4))
                part=f"{arm} ${cpo_s} per outcome ({outcomes} outcomes, ${_fmt_pct(round(spend+1e-12,2))} spend)"
            elif objective=='net_value' and has_out:
                ov=req.get('outcome_value_usd') or 0; ic=req.get('incentive_cost_usd') or 0
                nv = outcomes*(float(ov)-float(ic)) - spend
                part=f"{arm} net value ${_fmt_pct(round(nv+1e-12,2))}"
            else:
                part=f"{arm} results pending"
            if sec_pending:
                part += f"; {sec_metric} pending"
            elif sec_den>0:
                rate=(sec_num/sec_den)*100
                part += f"; {sec_metric} {_fmt_pct(round(rate+1e-12,4))}%"
            finding_parts.append(part)
        finding = ". ".join(finding_parts)
        out.append({
            "status":"analyzed",
            "comparison_id":comp_id,
            "arms":arms,
            "varied":varied,
            "held_fixed":held_fixed if held_fixed else ["audience","placement","offer","spend"],
            "finding": finding[:500]
        })
    return out