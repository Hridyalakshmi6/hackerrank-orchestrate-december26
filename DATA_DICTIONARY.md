# Data Dictionary (Phase 2 draft, from inspect_db.py)

## marketing_requests.csv (500 scored) / sample_marketing_requests.csv (37)
Cols: case_id, campaign_id, question, as_of, decision_deadline, budget_usd, objective, success_event, outcome_value_usd, incentive_cost_usd, secondary_metric, secondary_operator, secondary_limit_pct
- `objective` observed: `cost_per_outcome`, `net_value` (see case_36). 
- `outcome_value_usd`/`incentive_cost_usd` may be empty; request text may define signed contribution terms (case_36).
- `as_of` is evidence cutoff; `decision_deadline` for planning/timing.

## sample_output.csv (37) conventions observed
- Header exact: case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
- JSON cells are arrays of objects; `[]` when none; `null` for unknown/pending.
- `allocations_json`: {ad_variant_id, scope:{scope_id}, allocation_usd} (ints in samples).
- `unallocated_budget_usd`: numeric (budget - sum allocations).
- `decision_metrics_json`: includes funded and relevant non-funded candidates. Fields: ad_variant_id, scope{scope_id}, primary{name,value,unit,status}, secondary{name,value,unit,status,operator,limit,meets_limit}. Some rows also include `spend_usd` and `qualifying_outcomes` (case_02 style) — confirm when needed.
- `primary.status`/`secondary.status`: confirmed/pending/unavailable/partial_window/projected (per guide). Secondary `meets_limit` true/false/null.
- `creative_recommendations_json`: ad_variant_id (or null for new idea), element, proposed_change, reference?, reason?, source_id? (sample case_01 includes reason/source_id; guide shows reference+evidence_refs linkage) — follow request/guide.
- `comparisons_json`: analyzed uses real comparison_id/arm_ids; proposed uses comparison_id null and decision_rule. arms/varied/held_fixed are string lists.
- `evidence_refs_json`: {source_id, detail}.

## ads.sqlite (221)
table `ads`: ad_id PK, campaign_id, ad_copy, cta, media_path ('' when none), ad_source ('campaign'/'peer' etc), brand.
Join: ads.ad_id = delivery_report.ad_id; ads.campaign_id ties to request/brief.

## case_scopes.sqlite (1239)
table `case_scopes`: scope_id PK, case_id, country, region, audience, platform, channel, device, os, language, age_band, eligible (0/1), max_spend_usd (nullable).
Use eligible==1 scopes for allocation; case_id filters to request.

## ad_limits.sqlite (792)
table `ad_limits`: limit_id PK, scope_id, ad_id, max_spend_usd, remaining_capacity, effective_on, reported_on, reason.
Filter by scope/ad and effective_on/reported_on <= as_of (use latest applicable per pair) — confirm in code.

## delivery_report.sqlite (2155)
table `delivery_report`: delivery_id PK, scope_id, delivery_date, impressions, clicks, interactions, video_starts, spend_usd, ad_id.
Filter delivery_date <= as_of. Join to ads by ad_id; to scope by scope_id.

## outcome_reports.sqlite (4571)
table `outcome_reports`: report_id PK, delivery_id, event, stage ('funnel'/'outcome'), count (nullable), reported_on, settles_on, measurement_definition.
Use reported_on <= as_of; count null / settles_on after cutoff => pending/unavailable handling.

## secondary_reports.sqlite (2193)
table `secondary_reports`: report_id PK, delivery_id, metric, numerator, denominator, window_days, reported_on, settles_on.
Use reported_on <= as_of; numerator/denominator may be null (pending).

## ab_tests.sqlite (210)
table `ab_tests`: PK (comparison_id, arm_id, delivery_id), assignment_method, changed_element, held_fixed, reported_on.
Join delivery_id to delivery/outcome/secondary for arm metrics; reported_on <= as_of.

## video_segment_metrics.sqlite (594)
table `video_segment_metrics`: segment_report_id PK, delivery_id, segment_start_ms, segment_end_ms, playbacks_at_start, playbacks_at_end, cta_clicks, reported_on.
Use for timestamp evidence (ms -> mm:ss).

## campaign_briefs (dataset/campaign_briefs/*.md)
Named by brand (e.g., starbucks.md) but contain `Campaign ID` line (e.g., campaign_03). Need mapping campaign_id -> brief file.

## Key joins / rules
- request.case_id -> case_scopes.case_id
- request.campaign_id -> brief (by Campaign ID) and ads.campaign_id
- case_scopes.scope_id -> delivery_report.scope_id / ad_limits.scope_id
- delivery_report.ad_id -> ads.ad_id
- delivery_report.delivery_id -> outcome_reports.delivery_id / secondary_reports.delivery_id / video_segment_metrics.delivery_id / ab_tests.delivery_id
- Respect as_of: only records reported/delivered by cutoff count as confirmed evidence; pending if settles/report after as_of.
- Never allocate to ineligible scopes or violate scope max_spend/ad limits/remaining budget.