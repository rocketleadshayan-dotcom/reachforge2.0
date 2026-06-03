import uuid
from datetime import datetime
from sqlalchemy import String, Text, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(200))
    brand_dna_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("brand_dna.id", ondelete="SET NULL"), nullable=True)
    account_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("linkedin_accounts.id", ondelete="SET NULL"), nullable=True)

    status: Mapped[str] = mapped_column(String(50), default="draft")  # draft, active, paused, completed
    workflow: Mapped[str] = mapped_column(Text, default="{}")  # React Flow JSON

    # Lead sourcing
    lead_source: Mapped[str] = mapped_column(String(50), default="manual")  # manual, linkedin_search
    search_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_icp: Mapped[str | None] = mapped_column(Text, nullable=True)

    daily_limit: Mapped[int] = mapped_column(Integer, default=20)
    is_running: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    campaign_leads: Mapped[list["CampaignLead"]] = relationship("CampaignLead", back_populates="campaign", cascade="all, delete-orphan")
