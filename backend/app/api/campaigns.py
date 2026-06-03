import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.campaign import Campaign, CampaignAccount
from app.models.account import LinkedInAccount
from app.models.brand_dna import BrandDNA

router = APIRouter()


class CampaignCreate(BaseModel):
    name: str
    brand_dna_id: uuid.UUID
    account_ids: list[uuid.UUID]
    connections_per_day: int = 20
    dms_per_day: int = 30
    batch_size: int = 10
    start_time: str = "09:00"
    end_time: str = "17:00"
    goal: str = "book_a_call"
    cta_text: Optional[str] = None
    booking_link: Optional[str] = None
    example_messages: list[str] = []
    omnichannel_enabled: bool = False


class CampaignOut(BaseModel):
    id: uuid.UUID
    name: str
    brand_dna_id: uuid.UUID
    connections_per_day: int
    dms_per_day: int
    batch_size: int
    start_time: str
    end_time: str
    goal: str
    cta_text: Optional[str]
    booking_link: Optional[str]
    example_messages: list
    omnichannel_enabled: bool
    status: str
    account_ids: list[uuid.UUID] = []

    class Config:
        from_attributes = True


@router.get("/", response_model=list[CampaignOut])
async def list_campaigns(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Campaign).order_by(Campaign.created_at.desc()))
    campaigns = result.scalars().all()
    out = []
    for c in campaigns:
        ca_result = await db.execute(select(CampaignAccount).where(CampaignAccount.campaign_id == c.id))
        account_ids = [ca.account_id for ca in ca_result.scalars().all()]
        d = CampaignOut.model_validate(c)
        d.account_ids = account_ids
        out.append(d)
    return out


@router.post("/", response_model=CampaignOut, status_code=201)
async def create_campaign(data: CampaignCreate, db: AsyncSession = Depends(get_db)):
    dna = await db.get(BrandDNA, data.brand_dna_id)
    if not dna:
        raise HTTPException(status_code=404, detail="Brand DNA not found")

    campaign = Campaign(
        name=data.name,
        brand_dna_id=data.brand_dna_id,
        connections_per_day=data.connections_per_day,
        dms_per_day=data.dms_per_day,
        batch_size=data.batch_size,
        start_time=data.start_time,
        end_time=data.end_time,
        goal=data.goal,
        cta_text=data.cta_text,
        booking_link=data.booking_link,
        example_messages=data.example_messages,
        omnichannel_enabled=data.omnichannel_enabled,
    )
    db.add(campaign)
    await db.flush()

    for account_id in data.account_ids:
        acct = await db.get(LinkedInAccount, account_id)
        if not acct:
            raise HTTPException(status_code=404, detail=f"Account {account_id} not found")
        db.add(CampaignAccount(campaign_id=campaign.id, account_id=account_id))

    await db.commit()
    await db.refresh(campaign)

    d = CampaignOut.model_validate(campaign)
    d.account_ids = data.account_ids
    return d


@router.get("/{campaign_id}", response_model=CampaignOut)
async def get_campaign(campaign_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    ca_result = await db.execute(select(CampaignAccount).where(CampaignAccount.campaign_id == campaign_id))
    account_ids = [ca.account_id for ca in ca_result.scalars().all()]
    d = CampaignOut.model_validate(campaign)
    d.account_ids = account_ids
    return d


@router.patch("/{campaign_id}/status")
async def set_campaign_status(campaign_id: uuid.UUID, status: str, db: AsyncSession = Depends(get_db)):
    valid = {"draft", "active", "paused", "completed"}
    if status not in valid:
        raise HTTPException(status_code=400, detail=f"Status must be one of {valid}")
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.status = status
    await db.commit()
    return {"status": status}


@router.delete("/{campaign_id}", status_code=204)
async def delete_campaign(campaign_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import text
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    aid = str(campaign_id)
    await db.execute(text("DELETE FROM outreach_events WHERE prospect_id IN (SELECT id FROM prospects WHERE campaign_id = :id)"), {"id": aid})
    await db.execute(text("DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE prospect_id IN (SELECT id FROM prospects WHERE campaign_id = :id))"), {"id": aid})
    await db.execute(text("DELETE FROM conversations WHERE prospect_id IN (SELECT id FROM prospects WHERE campaign_id = :id)"), {"id": aid})
    await db.execute(text("DELETE FROM prospects WHERE campaign_id = :id"), {"id": aid})
    await db.execute(text("DELETE FROM campaign_accounts WHERE campaign_id = :id"), {"id": aid})
    await db.execute(text("DELETE FROM campaigns WHERE id = :id"), {"id": aid})
    await db.commit()
