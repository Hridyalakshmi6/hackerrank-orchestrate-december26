from __future__ import annotations
from typing import Any
import math


def latest_secondary(reports: list[dict]):
    out = {}
    for r in reports:
        k = (r.get("delivery_id"), r.get("metric"))
        prev = out.get(k)
        if prev is None or str(r.get("reported_on")) >= str(prev.get("reported_on")):
            out[k] = r
    return out


def pick_outcome(outcomes: list[dict], delivery_id: str, success_event: str):
    cands = [r for r in outcomes if r.get("delivery_id") == delivery_id and r.get("event") == success_event]
    if not cands:
        cands = [r for r in outcomes if r.get("delivery_id") == delivery_id and r.get("stage") == "outcome"]
    if not cands:
        return None
    cands.sort(key=lambda r: (str(r.get("reported_on")), str(r.get("report_id"))))
    return cands[-1]


def _trim(v: float):
    # match sample style: up to 2 decimals, trim trailing zeros; keep ints as ints
    v = round(v + 1e-12, 6)
    if abs(v - round(v)) < 1e-9:
        return int(round(v))
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    if "." not in s:
        return int(s)
    return float(s)


def build_ad_scope_metrics(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    req = ctx["request"]
    as_of = ctx["as_of"]
    objective = req.get("objective")
    success_event = req.get("success_event")
    secondary_metric = req.get("secondary_metric")
    secondary_op = req.get("secondary_operator")
    secondary_limit = req.get("secondary_limit_pct")

    groups: dict[tuple[str, str], list[dict]] = {}
    for d in ctx["deliveries"]:
        k = (d["ad_id"], d["scope_id"])
        groups.setdefault(k, []).append(d)

    sec_latest = latest_secondary(ctx["secondary_reports"])

    metrics = []
    for (ad_id, scope_id), dels in sorted(groups.items()):
        spend = sum(float(d.get("spend_usd") or 0) for d in dels)
        impressions = sum(int(d.get("impressions") or 0) for d in dels)
        clicks = sum(int(d.get("clicks") or 0) for d in dels)

        qualifying_total = 0
        any_pending = False
        outcome_reports_used = []
        for d in dels:
            o = pick_outcome(ctx["outcomes"], d["delivery_id"], success_event)
            if o is None:
                continue
            outcome_reports_used.append(o)
            count = o.get("count")
            settles = o.get("settles_on")
            if count is None or (settles and str(settles) > str(as_of)):
                any_pending = True
            else:
                qualifying_total += int(count)

        primary_name = "cost_per_outcome" if objective == "cost_per_outcome" else "net_value"
        if not outcome_reports_used:
            primary = {"name": primary_name, "value": None, "unit": "USD", "status": "unavailable"}
            qualifying_outcomes = None
        elif any_pending:
            primary = {"name": primary_name, "value": None, "unit": "USD", "status": "pending"}
            qualifying_outcomes = None
        else:
            if objective == "cost_per_outcome":
                if qualifying_total <= 0:
                    primary = {"name": primary_name, "value": None, "unit": "USD", "status": "unavailable"}
                    qualifying_outcomes = 0
                else:
                    primary = {"name": primary_name, "value": _trim(spend / qualifying_total), "unit": "USD", "status": "confirmed"}
                    qualifying_outcomes = qualifying_total
            else:
                ov = req.get("outcome_value_usd")
                ic = req.get("incentive_cost_usd")
                ovf = float(ov) if ov is not None else 0.0
                icf = float(ic) if ic is not None else 0.0
                v = qualifying_total * (ovf - icf) - spend
                primary = {"name": "net_value", "value": _trim(v), "unit": "USD", "status": "confirmed"}
                qualifying_outcomes = qualifying_total

        # secondary
        sec_reps = [sec_latest.get((d["delivery_id"], secondary_metric)) for d in dels]
        sec_reps = [r for r in sec_reps if r is not None]
        if not sec_reps:
            secondary = {"name": secondary_metric, "value": None, "unit": "percent", "status": "unavailable", "operator": secondary_op, "limit": secondary_limit, "meets_limit": None}
        else:
            any_sec_pending = False
            num_sum = 0
            den_sum = 0
            for r in sec_reps:
                settles = r.get("settles_on")
                n = r.get("numerator")
                d = r.get("denominator")
                if n is None or d is None or (settles and str(settles) > str(as_of)):
                    any_sec_pending = True
                else:
                    num_sum += int(n)
                    den_sum += int(d)
            if any_sec_pending:
                secondary = {"name": secondary_metric, "value": None, "unit": "percent", "status": "pending", "operator": secondary_op, "limit": secondary_limit, "meets_limit": None}
            elif den_sum == 0:
                secondary = {"name": secondary_metric, "value": None, "unit": "percent", "status": "unavailable", "operator": secondary_op, "limit": secondary_limit, "meets_limit": None}
            else:
                v = _trim((num_sum / den_sum) * 100.0)
                meets = None
                if secondary_limit is not None:
                    lim = float(secondary_limit)
                    if secondary_op == "<=":
                        meets = v <= lim + 1e-9
                    elif secondary_op == "<":
                        meets = v < lim - 1e-9
                    elif secondary_op == ">=":
                        meets = v >= lim - 1e-9
                    elif secondary_op == ">":
                        meets = v > lim + 1e-9
                    elif secondary_op == "==":
                        meets = abs(v - lim) < 1e-9
                secondary = {"name": secondary_metric, "value": v, "unit": "percent", "status": "confirmed", "operator": secondary_op, "limit": float(secondary_limit) if secondary_limit is not None else None, "meets_limit": meets}

        metrics.append({
            "ad_variant_id": ad_id,
            "scope": {"scope_id": scope_id},
            "spend_usd": _trim(spend),
            "qualifying_outcomes": qualifying_outcomes,
            "impressions": impressions,
            "clicks": clicks,
            "primary": primary,
            "secondary": secondary,
            "delivery_ids": [d["delivery_id"] for d in dels],
        })
    return metrics