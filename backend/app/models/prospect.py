import uuid
from datetime import datetime
from sqlalchemy import String, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Prospect(Base):
    __tablename__ = "prospects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE"))
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("linkedin_accounts.id"))

    # LinkedIn profile data
    linkedin_url: Mapped[str] = mapped_column(String(500))
    linkedin_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    company: Mapped[str | None] = mapped_column(String(300), nullable=True)
    location: Mapped[str | None] = mapped_column(String(300), nullable=True)
    profile_data: Mapped[dict] = mapped_column(JSON, default=dict)

    # AI qualification
    qualification_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    qualification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Omnichannel enrichment
    email: Mapped[str | None] = mapped_column(String(300), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    enrichment_attempted: Mapped[bool] = mapped_column(default=False)

    # Status pipeline
    status: Mapped[str] = mapped_column(String(50), default="queued")
    # queued → connection_sent → connection_accepted → dm_sent → replied → follow_up_sent → converted | dropped

    connection_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    connection_accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dm_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_reply_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="prospects")
    account: Mapped["LinkedInAccount"] = relationship("LinkedInAccount", back_populates="prospects")
    outreach_events: Mapped[list["OutreachEvent"]] = relationship("OutreachEvent", back_populates="prospect", cascade="all, delete-orphan")
    conversations: Mapped[list["Conversation"]] = relationship("Conversation", back_populates="prospect", cascade="all, delete-orphan")
