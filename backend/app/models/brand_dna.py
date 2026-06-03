import uuid
from datetime import datetime
from sqlalchemy import String, Text, DateTime, JSON, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class BrandDNA(Base):
    __tablename__ = "brand_dna"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    scraped_website_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Structured ICP fields
    icp_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualification_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualification_threshold: Mapped[float] = mapped_column(Float, default=0.7)

    # Messaging
    messaging_angles: Mapped[str | None] = mapped_column(Text, nullable=True)
    personalization_approach: Mapped[str | None] = mapped_column(Text, nullable=True)
    core_value_prop: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Company context
    industry: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_mindset: Mapped[str | None] = mapped_column(Text, nullable=True)
    competitors: Mapped[str | None] = mapped_column(Text, nullable=True)
    differentiators: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_guidelines: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Qdrant collection for this DNA's vectors
    vector_collection_id: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # AI-generated insights summary (populated after processing)
    ai_insights: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Processing state
    processing_status: Mapped[str] = mapped_column(String(50), default="pending")  # pending, processing, ready, error
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    documents: Mapped[list["BrandDNADocument"]] = relationship("BrandDNADocument", back_populates="brand_dna", cascade="all, delete-orphan")
    campaigns: Mapped[list["Campaign"]] = relationship("Campaign", back_populates="brand_dna")


class BrandDNADocument(Base):
    __tablename__ = "brand_dna_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    brand_dna_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("brand_dna.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(500))
    file_path: Mapped[str] = mapped_column(String(500))
    file_type: Mapped[str] = mapped_column(String(50))
    vector_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    brand_dna: Mapped["BrandDNA"] = relationship("BrandDNA", back_populates="documents")
