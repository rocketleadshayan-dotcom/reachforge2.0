import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, Text, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class LinkedInAccount(Base):
    __tablename__ = "linkedin_accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(300), unique=True)
    proxy_host: Mapped[str] = mapped_column(String(200), default="")
    proxy_port: Mapped[int] = mapped_column(Integer)
    proxy_username: Mapped[str | None] = mapped_column(String(200), nullable=True)
    proxy_password_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    daily_connection_limit: Mapped[int] = mapped_column(Integer, default=20)
    daily_dm_limit: Mapped[int] = mapped_column(Integer, default=30)
    connections_sent_today: Mapped[int] = mapped_column(Integer, default=0)
    dms_sent_today: Mapped[int] = mapped_column(Integer, default=0)
    last_reset_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # li_at is LinkedIn's main session cookie — safer than storing password
    li_at_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    # password kept optional for legacy; cookie-based auth is preferred
    password_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    session_cookie: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="active")  # active, paused, flagged, error
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Warm-up: ramps from 3 → daily_connection_limit over 14 days starting from this date
    warmup_start_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.utcnow)
    # Timezone for business-hours enforcement, e.g. "America/New_York"
    timezone: Mapped[str] = mapped_column(String(100), default="UTC")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    campaign_accounts: Mapped[list["CampaignAccount"]] = relationship("CampaignAccount", back_populates="account")
    prospects: Mapped[list["Prospect"]] = relationship("Prospect", back_populates="account")
