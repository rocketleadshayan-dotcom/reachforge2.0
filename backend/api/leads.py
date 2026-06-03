import io
import csv
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models.lead import Lead, CampaignLead
from models.campaign import Campaign

router = APIRouter()


def _normalize_linkedin_url(url: str) -> str:
    url = url.strip()
    if not url.startswith("http"):
        if "linkedin.com" in url:
            url = "https://www." + url.lstrip("www.").lstrip("/")
        else:
            url = "https://" + url
    return url


class LeadCreate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    headline: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: str
    email: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None


class LeadOut(BaseModel):
    id: str
    first_name: Optional[str]
    last_name: Optional[str]
    headline: Optional[str]
    company: Optional[str]
    location: Optional[str]
    linkedin_url: str
    email: Optional[str]
    phone: Optional[str]
    notes: Optional[str]
    source: str
    created_at: datetime

    class Config:
        from_attributes = True


class CampaignLeadOut(BaseModel):
    id: str
    campaign_id: str
    lead_id: str
    status: str
    current_node_id: Optional[str]
    next_action_at: Optional[datetime]
    connected_at: Optional[datetime]
    last_activity_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    lead: LeadOut

    class Config:
        from_attributes = True


@router.get("/", response_model=list[LeadOut])
async def list_leads(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Lead).order_by(Lead.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=LeadOut)
async def create_lead(data: LeadCreate, db: AsyncSession = Depends(get_db)):
    d = data.model_dump()
    d["linkedin_url"] = _normalize_linkedin_url(d["linkedin_url"])
    lead = Lead(**d, source="manual")
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    return lead


@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    content = await file.read()
    text = content.decode("utf-8-sig", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))

    created = 0
    errors = []
    for i, row in enumerate(reader):
        url = (row.get("linkedin_url") or row.get("LinkedIn URL") or row.get("url") or "").strip()
        if not url:
            errors.append(f"Row {i+2}: missing linkedin_url")
            continue
        url = _normalize_linkedin_url(url)
        lead = Lead(
            first_name=(row.get("first_name") or row.get("First Name") or "").strip() or None,
            last_name=(row.get("last_name") or row.get("Last Name") or "").strip() or None,
            headline=(row.get("headline") or row.get("Headline") or "").strip() or None,
            company=(row.get("company") or row.get("Company") or "").strip() or None,
            location=(row.get("location") or row.get("Location") or "").strip() or None,
            linkedin_url=url,
            email=(row.get("email") or row.get("Email") or "").strip() or None,
            source="csv_import",
        )
        db.add(lead)
        created += 1

    await db.commit()
    return {"created": created, "errors": errors}


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(lead_id: str, db: AsyncSession = Depends(get_db)):
    lead = await db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "Lead not found")
    await db.delete(lead)
    await db.commit()


# Campaign-lead operations
@router.get("/campaign/{campaign_id}", response_model=list[CampaignLeadOut])
async def get_campaign_leads(campaign_id: str, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        select(CampaignLead)
        .options(selectinload(CampaignLead.lead))
        .where(CampaignLead.campaign_id == campaign_id)
        .order_by(CampaignLead.created_at.desc())
    )
    return result.scalars().all()


@router.post("/campaign/{campaign_id}/add")
async def add_leads_to_campaign(
    campaign_id: str,
    lead_ids: list[str],
    db: AsyncSession = Depends(get_db),
):
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")

    # Check which leads are already in campaign
    existing = await db.execute(
        select(CampaignLead.lead_id).where(CampaignLead.campaign_id == campaign_id)
    )
    existing_ids = {r[0] for r in existing}

    added = 0
    for lid in lead_ids:
        if lid not in existing_ids:
            cl = CampaignLead(campaign_id=campaign_id, lead_id=lid)
            db.add(cl)
            added += 1

    await db.commit()
    return {"added": added}


@router.delete("/campaign/{campaign_id}/remove/{lead_id}", status_code=204)
async def remove_lead_from_campaign(campaign_id: str, lead_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CampaignLead).where(
            CampaignLead.campaign_id == campaign_id,
            CampaignLead.lead_id == lead_id,
        )
    )
    cl = result.scalar_one_or_none()
    if not cl:
        raise HTTPException(404, "Lead not in campaign")
    await db.delete(cl)
    await db.commit()
