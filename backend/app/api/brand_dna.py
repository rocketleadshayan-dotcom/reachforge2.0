import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.brand_dna import BrandDNA, BrandDNADocument
from app.services.brand_dna_service import BrandDNAService

router = APIRouter()


class BrandDNACreate(BaseModel):
    name: str
    website_url: Optional[str] = None
    icp_description: Optional[str] = None
    qualification_criteria: Optional[str] = None
    qualification_threshold: float = 0.7
    messaging_angles: Optional[str] = None
    personalization_approach: Optional[str] = None
    core_value_prop: Optional[str] = None
    industry: Optional[str] = None
    customer_mindset: Optional[str] = None
    competitors: Optional[str] = None
    differentiators: Optional[str] = None
    brand_guidelines: Optional[str] = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    file_type: str

    class Config:
        from_attributes = True


class BrandDNAOut(BaseModel):
    id: uuid.UUID
    name: str
    website_url: Optional[str]
    icp_description: Optional[str]
    qualification_criteria: Optional[str]
    qualification_threshold: float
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
    documents: list[DocumentOut] = []

    class Config:
        from_attributes = True


@router.get("/", response_model=list[BrandDNAOut])
async def list_brand_dnas(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BrandDNA)
        .options(selectinload(BrandDNA.documents))
        .order_by(BrandDNA.created_at.desc())
    )
    return result.scalars().all()


@router.post("/", response_model=BrandDNAOut)
async def create_brand_dna(
    data: BrandDNACreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    dna = BrandDNA(**data.model_dump())
    db.add(dna)
    await db.commit()
    await db.refresh(dna)

    service = BrandDNAService(db)
    background_tasks.add_task(service.process_dna, str(dna.id))
    return dna


@router.get("/{dna_id}", response_model=BrandDNAOut)
async def get_brand_dna(dna_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BrandDNA).options(selectinload(BrandDNA.documents)).where(BrandDNA.id == dna_id)
    )
    dna = result.scalar_one_or_none()
    if not dna:
        raise HTTPException(status_code=404, detail="Brand DNA not found")
    return dna


@router.patch("/{dna_id}", response_model=BrandDNAOut)
async def update_brand_dna(
    dna_id: uuid.UUID,
    data: BrandDNACreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(BrandDNA).where(BrandDNA.id == dna_id))
    dna = result.scalar_one_or_none()
    if not dna:
        raise HTTPException(status_code=404, detail="Brand DNA not found")

    for k, v in data.model_dump(exclude_none=True).items():
        setattr(dna, k, v)
    dna.processing_status = "pending"

    await db.commit()
    await db.refresh(dna)

    service = BrandDNAService(db)
    background_tasks.add_task(service.process_dna, str(dna.id))
    return dna


@router.delete("/{dna_id}", status_code=204)
async def delete_brand_dna(dna_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import text
    dna = await db.get(BrandDNA, dna_id)
    if not dna:
        raise HTTPException(status_code=404, detail="Brand DNA not found")

    aid = str(dna_id)
    # Remove documents and clear FK references before deleting
    await db.execute(text("DELETE FROM brand_dna_documents WHERE brand_dna_id = :id"), {"id": aid})
    await db.execute(text("UPDATE campaigns SET brand_dna_id = NULL WHERE brand_dna_id = :id"), {"id": aid})
    await db.execute(text("DELETE FROM brand_dna WHERE id = :id"), {"id": aid})
    await db.commit()

    # Clean up Qdrant vector collection if it exists
    try:
        from app.ai.vector_store import VectorStore
        VectorStore().delete_collection(f"dna_{aid}")
    except Exception:
        pass


@router.post("/{dna_id}/documents", response_model=DocumentOut)
async def upload_document(
    dna_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    result = await db.execute(select(BrandDNA).where(BrandDNA.id == dna_id))
    dna = result.scalar_one_or_none()
    if not dna:
        raise HTTPException(status_code=404, detail="Brand DNA not found")

    service = BrandDNAService(db)
    doc = await service.upload_document(dna, file)
    background_tasks.add_task(service.vectorize_document, str(doc.id))
    return doc


@router.delete("/{dna_id}/documents/{doc_id}", status_code=204)
async def delete_document(dna_id: uuid.UUID, doc_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BrandDNADocument).where(
            BrandDNADocument.id == doc_id,
            BrandDNADocument.brand_dna_id == dna_id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    service = BrandDNAService(db)
    await service.delete_document(doc)
