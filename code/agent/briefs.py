from __future__ import annotations
from pathlib import Path
from .db import DATASET

def brief_path_for_campaign(campaign_id: str) -> Path | None:
    # briefs named by brand but contain "Campaign ID `campaign_xx`"
    briefs = DATASET / "campaign_briefs"
    needle = f"`{campaign_id}`"
    for p in sorted(briefs.glob("*.md")):
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if needle in txt or f"Campaign ID {campaign_id}" in txt:
            return p
    # fallback direct
    p = briefs / f"{campaign_id}.md"
    return p if p.exists() else None

def read_brief(campaign_id: str) -> dict:
    p = brief_path_for_campaign(campaign_id)
    return {"campaign_id": campaign_id, "path": str(p.relative_to(DATASET.parent)) if p else None,
            "text": p.read_text(encoding="utf-8", errors="ignore") if p else ""}