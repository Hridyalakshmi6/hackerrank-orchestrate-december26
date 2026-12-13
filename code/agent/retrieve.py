from __future__ import annotations
import csv
from dataclasses import dataclass
from typing import Any
from .db import connect, rows, one
from .briefs import read_brief


def _as_of_ok(date_str: str | None, as_of: str) -> bool:
    return bool(date_str) and str(date_str) <= str(as_of)


def load_requests(path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def get_request(case_id: str, requests_path) -> dict[str, Any]:
    for r in load_requests(requests_path):
        if r["case_id"] == case_id:
            # normalize numeric fields
            for k in ["budget_usd", "outcome_value_usd", "incentive_cost_usd", "secondary_limit_pct"]:
                v = r.get(k)
                if v is None or str(v).strip() == "":
                    r[k] = None
                else:
                    try:
                        r[k] = float(v)
                    except Exception:
                        pass
            return r
    raise KeyError(case_id)


def retrieve_case(case_id: str, requests_path) -> dict[str, Any]:
    req = get_request(case_id, requests_path)
    as_of = req["as_of"]
    campaign_id = req["campaign_id"]

    scopes_con = connect("case_scopes.sqlite")
    ads_con = connect("ads.sqlite")
    del_con = connect("delivery_report.sqlite")
    out_con = connect("outcome_reports.sqlite")
    sec_con = connect("secondary_reports.sqlite")
    lim_con = connect("ad_limits.sqlite")
    ab_con = connect("ab_tests.sqlite")
    vid_con = connect("video_segment_metrics.sqlite")

    scopes = rows(scopes_con, "SELECT * FROM case_scopes WHERE case_id=?", [case_id])
    eligible_scopes = [s for s in scopes if int(s.get("eligible") or 0) == 1]

    # ads for campaign + all ads referenced? need peer ads too maybe; load all.
    ads = rows(ads_con, "SELECT * FROM ads")
    ads_by_id = {a["ad_id"]: a for a in ads}
    campaign_ads = [a for a in ads if a.get("campaign_id") == campaign_id]

    scope_ids = [s["scope_id"] for s in scopes]
    deliveries = []
    if scope_ids:
        ph = ",".join(["?"] * len(scope_ids))
        deliveries = rows(del_con, f"SELECT * FROM delivery_report WHERE scope_id IN ({ph}) ORDER BY delivery_date,delivery_id", scope_ids)
    deliveries = [d for d in deliveries if _as_of_ok(d.get("delivery_date"), as_of)]

    delivery_ids = [d["delivery_id"] for d in deliveries]
    outcomes = []
    secondaries = []
    segments = []
    ab_rows = []
    if delivery_ids:
        ph = ",".join(["?"] * len(delivery_ids))
        outcomes = rows(out_con, f"SELECT * FROM outcome_reports WHERE delivery_id IN ({ph}) ORDER BY reported_on,report_id", delivery_ids)
        outcomes = [r for r in outcomes if _as_of_ok(r.get("reported_on"), as_of)]
        secondaries = rows(sec_con, f"SELECT * FROM secondary_reports WHERE delivery_id IN ({ph}) ORDER BY reported_on,report_id", delivery_ids)
        # keep all reported_on <= as_of (includes pending with settles_on after)
        secondaries = [r for r in secondaries if _as_of_ok(r.get("reported_on"), as_of)]
        segments = rows(vid_con, f"SELECT * FROM video_segment_metrics WHERE delivery_id IN ({ph}) ORDER BY segment_start_ms,segment_report_id", delivery_ids)
        segments = [r for r in segments if _as_of_ok(r.get("reported_on"), as_of)]
        ab_rows = rows(ab_con, f"SELECT * FROM ab_tests WHERE delivery_id IN ({ph}) ORDER BY comparison_id,arm_id,delivery_id", delivery_ids)
        ab_rows = [r for r in ab_rows if _as_of_ok(r.get("reported_on"), as_of)]

    # ad limits for case scopes
    limits = []
    if scope_ids:
        ph = ",".join(["?"] * len(scope_ids))
        limits = rows(lim_con, f"SELECT * FROM ad_limits WHERE scope_id IN ({ph}) ORDER BY effective_on,reported_on,limit_id", scope_ids)
        limits = [r for r in limits if _as_of_ok(r.get("effective_on"), as_of) or _as_of_ok(r.get("reported_on"), as_of)]

    for con in [scopes_con, ads_con, del_con, out_con, sec_con, lim_con, ab_con, vid_con]:
        con.close()

    return {
        "request": req,
        "as_of": as_of,
        "campaign_id": campaign_id,
        "brief": read_brief(campaign_id),
        "scopes": scopes,
        "eligible_scopes": eligible_scopes,
        "ads": ads,
        "ads_by_id": ads_by_id,
        "campaign_ads": campaign_ads,
        "deliveries": deliveries,
        "outcomes": outcomes,
        "secondary_reports": secondaries,
        "ad_limits": limits,
        "ab_rows": ab_rows,
        "video_segments": segments,
    }