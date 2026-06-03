import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.database import get_db
from app.models.conversation import Conversation, Message
from app.models.prospect import Prospect

router = APIRouter()


class MessageOut(BaseModel):
    id: uuid.UUID
    sender: str
    body: str
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationOut(BaseModel):
    id: uuid.UUID
    prospect_id: uuid.UUID
    channel: str
    has_unread: bool
    is_human_override: bool
    prospect_name: Optional[str] = None
    prospect_company: Optional[str] = None
    prospect_headline: Optional[str] = None
    last_message: Optional[str] = None
    updated_at: datetime
    messages: list[MessageOut] = []

    class Config:
        from_attributes = True


class SendMessageRequest(BaseModel):
    body: str


@router.get("/", response_model=list[ConversationOut])
async def list_conversations(
    channel: Optional[str] = Query(None),
    has_unread: Optional[bool] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    q = select(Conversation)
    if channel:
        q = q.where(Conversation.channel == channel)
    if has_unread is not None:
        q = q.where(Conversation.has_unread == has_unread)
    q = q.order_by(Conversation.updated_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    convos = result.scalars().all()

    out = []
    for c in convos:
        prospect = await db.get(Prospect, c.prospect_id)
        msgs_result = await db.execute(
            select(Message)
            .where(Message.conversation_id == c.id)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        last_msg = msgs_result.scalar_one_or_none()

        d = ConversationOut.model_validate(c)
        if prospect:
            d.prospect_name = f"{prospect.first_name or ''} {prospect.last_name or ''}".strip()
            d.prospect_company = prospect.company
            d.prospect_headline = prospect.headline
        if last_msg:
            d.last_message = last_msg.body[:100]
        out.append(d)
    return out


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(conversation_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    convo = await db.get(Conversation, conversation_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    messages = msgs_result.scalars().all()

    prospect = await db.get(Prospect, convo.prospect_id)
    d = ConversationOut.model_validate(convo)
    d.messages = [MessageOut.model_validate(m) for m in messages]
    if prospect:
        d.prospect_name = f"{prospect.first_name or ''} {prospect.last_name or ''}".strip()
        d.prospect_company = prospect.company
        d.prospect_headline = prospect.headline

    # Mark as read
    for msg in messages:
        msg.is_read = True
    convo.has_unread = False
    await db.commit()

    return d


@router.post("/{conversation_id}/messages", response_model=MessageOut, status_code=201)
async def send_human_message(
    conversation_id: uuid.UUID,
    data: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    convo = await db.get(Conversation, conversation_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg = Message(
        conversation_id=conversation_id,
        sender="human_override",
        body=data.body,
        is_read=True,
    )
    db.add(msg)
    convo.is_human_override = True
    convo.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(msg)
    return msg


@router.patch("/{conversation_id}/override")
async def toggle_override(
    conversation_id: uuid.UUID,
    enabled: bool,
    db: AsyncSession = Depends(get_db),
):
    convo = await db.get(Conversation, conversation_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")
    convo.is_human_override = enabled
    await db.commit()
    return {"is_human_override": enabled}
