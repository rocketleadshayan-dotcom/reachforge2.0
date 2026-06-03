from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db
from models.brand_dna import BrandDNA
from services.brand_dna_service import process_brand_dna

router = APIRouter()


class BrandDNACreate(BaseModel):
    name: str
    website_url: Optional[str] = None
    icp_description: Optional[str] = None
    qualification_criteria: Optional[str] = None
    messaging_angles: Optional[str] = None
    personalization_approach: Optional[str] = None
    core_value_prop: Optional[str] = None
    industry: Optional[str] = None
    customer_mindset: Optional[str] = None
    competitors: Optional[str] = None
    differentiators: Optional[str] = None
    brand_guidelines: Optional[str] = None


class BrandDNAOut(BaseModel):
    id: str
    name: str
    website_url: Optional[str]
    icp_description: Optional[str]
    qualification_criteria: Optional[str]
    messaging_angles: Optional[str]
    personalization_approach: Optional[str]
    core_value_prop: Optional[str]
    industry: Optional[str]
    customer_mindset: Optional[str]
    competitors: Optional[str]
    differentiators: Optional[str]
    brand_guidelines: Optional[str]
    ai_insights: Optional[str]
    processing_status: str
    processing_error: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=list[BrandDNAOut])
async def list_dnas(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(BrandDNA).order_by(BrandDNA.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=BrandDNAOut)
async def create_dna(
    data: BrandDNACreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    dna = BrandDNA(**data.model_dump())
    db.add(dna)
    await db.commit()
    await db.refresh(dna)
    background_tasks.add_task(process_brand_dna, dna.id)
    return dna


@router.get("/{dna_id}", response_model=BrandDNAOut)
async def get_dna(dna_id: str, db: AsyncSession = Depends(get_db)):
    dna = await db.get(BrandDNA, dna_id)
    if not dna:
        raise HTTPException(404, "Brand DNA not found")
    return dna


@router.patch("/{dna_id}", response_model=BrandDNAOut)
async def update_dna(
    dna_id: str,
    data: BrandDNACreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    dna = await db.get(BrandDNA, dna_id)
    if not dna:
        raise HTTPException(404, "Brand DNA not found")

    for k, v in data.model_dump(exclude_none=True).items():
        setattr(dna, k, v)
    dna.processing_status = "pending"
    dna.ai_insights = None
    dna.updated_at = datetime.utcnow()

    await db.commit()
    await db.refresh(dna)
    background_tasks.add_task(process_brand_dna, dna.id)
    return dna


@router.delete("/{dna_id}", status_code=204)
async def delete_dna(dna_id: str, db: AsyncSession = Depends(get_db)):
    dna = await db.get(BrandDNA, dna_id)
    if not dna:
        raise HTTPException(404, "Brand DNA not found")
    await db.delete(dna)
    await db.commit()
