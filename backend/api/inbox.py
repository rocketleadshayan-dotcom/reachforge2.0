from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db
from models.activity import Message
from models.lead import Lead

router = APIRouter()


class MessageOut(BaseModel):
    id: str
    campaign_id: Optional[str]
    lead_id: str
    account_id: Optional[str]
    direction: str
    content: str
    thread_id: Optional[str]
    is_read: bool
    created_at: datetime
    lead_name: Optional[str] = None

    class Config:
        from_attributes = True


@router.get("/", response_model=list[MessageOut])
async def list_messages(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Message).order_by(Message.created_at.desc()).limit(200)
    )
    messages = result.scalars().all()

    out = []
    for m in messages:
        lead = await db.get(Lead, m.lead_id)
        d = MessageOut.model_validate(m)
        if lead:
            d.lead_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip() or lead.linkedin_url
        out.append(d)
    return out


@router.post("/{message_id}/read")
async def mark_read(message_id: str, db: AsyncSession = Depends(get_db)):
    msg = await db.get(Message, message_id)
    if msg:
        msg.is_read = True
        await db.commit()
    return {"ok": True}
