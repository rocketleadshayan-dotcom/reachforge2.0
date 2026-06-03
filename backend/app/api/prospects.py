import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.prospect import Prospect

router = APIRouter()


class ProspectOut(BaseModel):
    id: uuid.UUID
    campaign_id: uuid.UUID
    linkedin_url: str
    first_name: Optional[str]
    last_name: Optional[str]
    headline: Optional[str]
    company: Optional[str]
    location: Optional[str]
    qualification_score: Optional[float]
    status: str
    email: Optional[str]

    class Config:
        from_attributes = True


@router.get("/", response_model=list[ProspectOut])
async def list_prospects(
    campaign_id: Optional[uuid.UUID] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    q = select(Prospect)
    if campaign_id:
        q = q.where(Prospect.campaign_id == campaign_id)
    if status:
        q = q.where(Prospect.status == status)
    q = q.order_by(Prospect.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{prospect_id}", response_model=ProspectOut)
async def get_prospect(prospect_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    p = await db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prospect not found")
    return p


@router.patch("/{prospect_id}/status")
async def update_prospect_status(
    prospect_id: uuid.UUID,
    status: str,
    db: AsyncSession = Depends(get_db),
):
    p = await db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prospect not found")
    p.status = status
    await db.commit()
    return {"status": status}
