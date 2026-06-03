import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime
from database import get_db
from models.campaign import Campaign
from models.lead import CampaignLead

router = APIRouter()

DEFAULT_WORKFLOW = {
    "nodes": [
        {"id": "1", "type": "startNode", "data": {"label": "Start"}, "position": {"x": 300, "y": 50}},
        {"id": "2", "type": "viewProfileNode", "data": {"label": "View Profile"}, "position": {"x": 300, "y": 150}},
        {"id": "3", "type": "delayNode", "data": {"label": "Wait 1 day", "days": 1, "hours": 0}, "position": {"x": 300, "y": 260}},
        {"id": "4", "type": "sendConnectionNode", "data": {"label": "Send Connection", "note": "Hi {{first_name}}, I came across your profile and would love to connect!"}, "position": {"x": 300, "y": 370}},
        {"id": "5", "type": "delayNode", "data": {"label": "Wait 3 days", "days": 3, "hours": 0}, "position": {"x": 300, "y": 480}},
        {"id": "6", "type": "checkAcceptedNode", "data": {"label": "Accepted?", "timeout_days": 7}, "position": {"x": 300, "y": 590}},
        {"id": "7", "type": "sendDMNode", "data": {"label": "Send DM", "template": "Hi {{first_name}}, thanks for connecting! I wanted to reach out because..."}, "position": {"x": 300, "y": 700}},
        {"id": "8", "type": "endNode", "data": {"label": "End"}, "position": {"x": 300, "y": 810}},
    ],
    "edges": [
        {"id": "e1-2", "source": "1", "target": "2", "type": "smoothstep"},
        {"id": "e2-3", "source": "2", "target": "3", "type": "smoothstep"},
        {"id": "e3-4", "source": "3", "target": "4", "type": "smoothstep"},
        {"id": "e4-5", "source": "4", "target": "5", "type": "smoothstep"},
        {"id": "e5-6", "source": "5", "target": "6", "type": "smoothstep"},
        {"id": "e6-7", "source": "6", "target": "7", "type": "smoothstep", "label": "Accepted"},
        {"id": "e7-8", "source": "7", "target": "8", "type": "smoothstep"},
    ],
}


class CampaignCreate(BaseModel):
    name: str
    brand_dna_id: Optional[str] = None
    account_id: Optional[str] = None
    lead_source: str = "manual"
    search_query: Optional[str] = None
    target_icp: Optional[str] = None
    daily_limit: int = 20
    workflow: Optional[Any] = None  # React Flow JSON


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    brand_dna_id: Optional[str] = None
    account_id: Optional[str] = None
    status: Optional[str] = None
    lead_source: Optional[str] = None
    search_query: Optional[str] = None
    target_icp: Optional[str] = None
    daily_limit: Optional[int] = None
    workflow: Optional[Any] = None


class CampaignOut(BaseModel):
    id: str
    name: str
    brand_dna_id: Optional[str]
    account_id: Optional[str]
    status: str
    workflow: Any
    lead_source: str
    search_query: Optional[str]
    target_icp: Optional[str]
    daily_limit: int
    is_running: bool
    lead_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=list[CampaignOut])
async def list_campaigns(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Campaign).order_by(Campaign.created_at.desc()))
    campaigns = result.scalars().all()

    out = []
    for c in campaigns:
        count_result = await db.execute(
            select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == c.id)
        )
        count = count_result.scalar() or 0
        d = CampaignOut.model_validate(c)
        d.workflow = json.loads(c.workflow) if c.workflow else {}
        d.lead_count = count
        out.append(d)
    return out


@router.post("/", response_model=CampaignOut)
async def create_campaign(data: CampaignCreate, db: AsyncSession = Depends(get_db)):
    workflow = data.workflow or DEFAULT_WORKFLOW
    campaign = Campaign(
        name=data.name,
        brand_dna_id=data.brand_dna_id,
        account_id=data.account_id,
        lead_source=data.lead_source,
        search_query=data.search_query,
        target_icp=data.target_icp,
        daily_limit=data.daily_limit,
        workflow=json.dumps(workflow),
    )
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)

    d = CampaignOut.model_validate(campaign)
    d.workflow = workflow
    return d


@router.get("/{campaign_id}", response_model=CampaignOut)
async def get_campaign(campaign_id: str, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    count_result = await db.execute(
        select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign_id)
    )
    d = CampaignOut.model_validate(campaign)
    d.workflow = json.loads(campaign.workflow) if campaign.workflow else {}
    d.lead_count = count_result.scalar() or 0
    return d


@router.patch("/{campaign_id}", response_model=CampaignOut)
async def update_campaign(campaign_id: str, data: CampaignUpdate, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")

    update = data.model_dump(exclude_none=True)
    if "workflow" in update and update["workflow"] is not None:
        update["workflow"] = json.dumps(update["workflow"])

    for k, v in update.items():
        setattr(campaign, k, v)

    campaign.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(campaign)

    d = CampaignOut.model_validate(campaign)
    d.workflow = json.loads(campaign.workflow) if campaign.workflow else {}
    return d


@router.post("/{campaign_id}/start", response_model=CampaignOut)
async def start_campaign(campaign_id: str, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    campaign.status = "active"
    await db.commit()
    await db.refresh(campaign)
    d = CampaignOut.model_validate(campaign)
    d.workflow = json.loads(campaign.workflow) if campaign.workflow else {}
    return d


@router.post("/{campaign_id}/pause", response_model=CampaignOut)
async def pause_campaign(campaign_id: str, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    campaign.status = "paused"
    await db.commit()
    await db.refresh(campaign)
    d = CampaignOut.model_validate(campaign)
    d.workflow = json.loads(campaign.workflow) if campaign.workflow else {}
    return d


@router.delete("/{campaign_id}", status_code=204)
async def delete_campaign(campaign_id: str, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    await db.delete(campaign)
    await db.commit()
