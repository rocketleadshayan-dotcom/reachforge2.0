import uuid
from datetime import datetime
from sqlalchemy import String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class BrandDNA(Base):
    __tablename__ = "brand_dna"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(200))
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    icp_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualification_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    messaging_angles: Mapped[str | None] = mapped_column(Text, nullable=True)
    personalization_approach: Mapped[str | None] = mapped_column(Text, nullable=True)
    core_value_prop: Mapped[str | None] = mapped_column(Text, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_mindset: Mapped[str | None] = mapped_column(Text, nullable=True)
    competitors: Mapped[str | None] = mapped_column(Text, nullable=True)
    differentiators: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_guidelines: Mapped[str | None] = mapped_column(Text, nullable=True)

    scraped_website_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_insights: Mapped[str | None] = mapped_column(Text, nullable=True)

    processing_status: Mapped[str] = mapped_column(String(50), default="pending")
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
