import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional
from app.database import get_db
from app.models.prospect import Prospect
from app.models.outreach_event import OutreachEvent
from app.models.campaign import Campaign

router = APIRouter()


@router.get("/overview")
async def get_overview(
    campaign_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    base = select(func.count(Prospect.id))
    if campaign_id:
        base = base.where(Prospect.campaign_id == campaign_id)

    total = (await db.execute(base)).scalar_one()

    statuses = ["queued", "connection_sent", "connection_accepted", "dm_sent", "replied", "converted"]
    counts = {}
    for s in statuses:
        q = select(func.count(Prospect.id)).where(Prospect.status == s)
        if campaign_id:
            q = q.where(Prospect.campaign_id == campaign_id)
        counts[s] = (await db.execute(q)).scalar_one()

    # Acceptance rate
    sent = counts.get("connection_sent", 0)
    accepted = (counts.get("connection_accepted", 0) + counts.get("dm_sent", 0) +
                counts.get("replied", 0) + counts.get("converted", 0))
    acceptance_rate = round(accepted / sent * 100, 1) if sent > 0 else 0

    # Reply rate
    dm_sent = counts.get("dm_sent", 0) + counts.get("replied", 0) + counts.get("converted", 0)
    replied = counts.get("replied", 0) + counts.get("converted", 0)
    reply_rate = round(replied / dm_sent * 100, 1) if dm_sent > 0 else 0

    return {
        "total_prospects": total,
        "by_status": counts,
        "acceptance_rate": acceptance_rate,
        "reply_rate": reply_rate,
    }


@router.get("/events")
async def get_event_stats(
    campaign_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    q = select(OutreachEvent.event_type, func.count(OutreachEvent.id)).group_by(OutreachEvent.event_type)
    result = await db.execute(q)
    return {row[0]: row[1] for row in result.all()}


@router.get("/campaigns")
async def get_campaign_stats(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Campaign))
    campaigns = result.scalars().all()

    stats = []
    for c in campaigns:
        total_q = select(func.count(Prospect.id)).where(Prospect.campaign_id == c.id)
        total = (await db.execute(total_q)).scalar_one()
        replied_q = select(func.count(Prospect.id)).where(
            and_(Prospect.campaign_id == c.id, Prospect.status.in_(["replied", "converted"]))
        )
        replied = (await db.execute(replied_q)).scalar_one()
        stats.append({
            "campaign_id": str(c.id),
            "campaign_name": c.name,
            "status": c.status,
            "total_prospects": total,
            "replies": replied,
        })
    return stats
