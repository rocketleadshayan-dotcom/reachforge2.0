from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models.campaign import Campaign
from models.lead import Lead, CampaignLead
from models.activity import Activity, Message
from models.account import LinkedInAccount

router = APIRouter()


@router.get("/overview")
async def overview(db: AsyncSession = Depends(get_db)):
    total_accounts = (await db.execute(select(func.count(LinkedInAccount.id)))).scalar() or 0
    connected_accounts = (await db.execute(
        select(func.count(LinkedInAccount.id)).where(LinkedInAccount.status == "connected")
    )).scalar() or 0

    total_campaigns = (await db.execute(select(func.count(Campaign.id)))).scalar() or 0
    active_campaigns = (await db.execute(
        select(func.count(Campaign.id)).where(Campaign.status == "active")
    )).scalar() or 0

    total_leads = (await db.execute(select(func.count(Lead.id)))).scalar() or 0

    connections_sent = (await db.execute(
        select(func.count(Activity.id)).where(Activity.type == "connection_sent", Activity.status == "success")
    )).scalar() or 0

    connections_accepted = (await db.execute(
        select(func.count(Activity.id)).where(Activity.type == "connection_accepted")
    )).scalar() or 0

    dms_sent = (await db.execute(
        select(func.count(Activity.id)).where(Activity.type == "dm_sent", Activity.status == "success")
    )).scalar() or 0

    replies = (await db.execute(
        select(func.count(Message.id)).where(Message.direction == "inbound")
    )).scalar() or 0

    acceptance_rate = round((connections_accepted / connections_sent * 100), 1) if connections_sent > 0 else 0.0
    reply_rate = round((replies / dms_sent * 100), 1) if dms_sent > 0 else 0.0

    return {
        "accounts": {"total": total_accounts, "connected": connected_accounts},
        "campaigns": {"total": total_campaigns, "active": active_campaigns},
        "leads": {"total": total_leads},
        "outreach": {
            "connections_sent": connections_sent,
            "connections_accepted": connections_accepted,
            "dms_sent": dms_sent,
            "replies": replies,
            "acceptance_rate": acceptance_rate,
            "reply_rate": reply_rate,
        },
    }


@router.get("/campaign/{campaign_id}")
async def campaign_stats(campaign_id: str, db: AsyncSession = Depends(get_db)):
    total = (await db.execute(
        select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign_id)
    )).scalar() or 0

    by_status = {}
    result = await db.execute(
        select(CampaignLead.status, func.count(CampaignLead.id))
        .where(CampaignLead.campaign_id == campaign_id)
        .group_by(CampaignLead.status)
    )
    for status, count in result:
        by_status[status] = count

    connections = (await db.execute(
        select(func.count(Activity.id)).where(
            Activity.campaign_id == campaign_id, Activity.type == "connection_sent", Activity.status == "success"
        )
    )).scalar() or 0

    dms = (await db.execute(
        select(func.count(Activity.id)).where(
            Activity.campaign_id == campaign_id, Activity.type == "dm_sent", Activity.status == "success"
        )
    )).scalar() or 0

    return {"total_leads": total, "by_status": by_status, "connections_sent": connections, "dms_sent": dms}
