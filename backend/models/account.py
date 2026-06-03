import uuid
from datetime import datetime, date
from sqlalchemy import String, Text, Integer, Boolean, Date, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class LinkedInAccount(Base):
    __tablename__ = "linkedin_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    label: Mapped[str] = mapped_column(String(200))
    li_at_cookie: Mapped[str] = mapped_column(Text)

    proxy_host: Mapped[str | None] = mapped_column(String(200), nullable=True)
    proxy_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    proxy_username: Mapped[str | None] = mapped_column(String(200), nullable=True)
    proxy_password: Mapped[str | None] = mapped_column(String(200), nullable=True)

    profile_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    profile_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    profile_picture_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending, connected, error
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    daily_connection_limit: Mapped[int] = mapped_column(Integer, default=20)
    daily_message_limit: Mapped[int] = mapped_column(Integer, default=50)
    connections_sent_today: Mapped[int] = mapped_column(Integer, default=0)
    messages_sent_today: Mapped[int] = mapped_column(Integer, default=0)
    last_reset_date: Mapped[str | None] = mapped_column(String(20), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
