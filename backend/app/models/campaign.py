import uuid
from datetime import datetime, time
from sqlalchemy import String, Integer, Boolean, Text, DateTime, Time, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    brand_dna_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("brand_dna.id"))

    # Limits
    connections_per_day: Mapped[int] = mapped_column(Integer, default=20)
    dms_per_day: Mapped[int] = mapped_column(Integer, default=30)
    batch_size: Mapped[int] = mapped_column(Integer, default=10)

    # Operating window (UTC)
    start_time: Mapped[str] = mapped_column(String(10), default="09:00")
    end_time: Mapped[str] = mapped_column(String(10), default="17:00")

    # Goal and CTA
    goal: Mapped[str] = mapped_column(String(100), default="book_a_call")  # book_a_call, get_reply, drive_demo
    cta_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    booking_link: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # AI style guides
    example_messages: Mapped[list] = mapped_column(JSON, default=list)

    # Omnichannel
    omnichannel_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    # Status
    status: Mapped[str] = mapped_column(String(50), default="draft")  # draft, active, paused, completed

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    brand_dna: Mapped["BrandDNA"] = relationship("BrandDNA", back_populates="campaigns")
    campaign_accounts: Mapped[list["CampaignAccount"]] = relationship("CampaignAccount", back_populates="campaign", cascade="all, delete-orphan")
    prospects: Mapped[list["Prospect"]] = relationship("Prospect", back_populates="campaign")


class CampaignAccount(Base):
    __tablename__ = "campaign_accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE"))
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("linkedin_accounts.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="campaign_accounts")
    account: Mapped["LinkedInAccount"] = relationship("LinkedInAccount", back_populates="campaign_accounts")
