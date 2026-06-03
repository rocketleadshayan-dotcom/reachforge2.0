import asyncio
import random
from datetime import datetime
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.account import LinkedInAccount
from app.models.prospect import Prospect
from app.models.outreach_event import OutreachEvent
from app.models.conversation import Conversation, Message
from app.models.campaign import Campaign
from app.linkedin.messenger import LinkedInMessenger
from app.ai.reply_generator import ReplyGenerator
from app.websocket import broadcast_from_worker
import structlog

log = structlog.get_logger()


@celery_app.task(name="app.workers.reply_checker.run_reply_checker", bind=True, max_retries=3)
def run_reply_checker(self):
    asyncio.run(_run_reply_checker())


async def _run_reply_checker():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect)
            .where(Prospect.status.in_(["dm_sent", "replied"]))
            .limit(100)
        )
        prospects = result.scalars().all()

        account_messengers: dict = {}
        for prospect in prospects:
            account_id = str(prospect.account_id)
            if account_id not in account_messengers:
                account = await db.get(LinkedInAccount, prospect.account_id)
                if not account or account.status != "active":
                    continue
                account_messengers[account_id] = (account, LinkedInMessenger(account))

            account, messenger = account_messengers[account_id]

            try:
                new_messages = await messenger.check_new_messages(prospect.linkedin_url)
            except Exception as e:
                log.error("Reply check failed", prospect_id=str(prospect.id), error=str(e))
                continue

            if not new_messages:
                await asyncio.sleep(random.uniform(2, 6))
                continue

            # Get or create conversation
            convo_result = await db.execute(
                select(Conversation).where(
                    Conversation.prospect_id == prospect.id,
                    Conversation.channel == "linkedin",
                )
            )
            convo = convo_result.scalar_one_or_none()
            if not convo:
                convo = Conversation(prospect_id=prospect.id, channel="linkedin")
                db.add(convo)
                await db.flush()

            for msg_text in new_messages:
                db.add(Message(
                    conversation_id=convo.id,
                    sender="prospect",
                    body=msg_text,
                    is_read=False,
                ))

            convo.has_unread = True
            convo.updated_at = datetime.utcnow()
            prospect.status = "replied"
            prospect.last_reply_at = datetime.utcnow()

            db.add(OutreachEvent(
                prospect_id=prospect.id,
                event_type="dm_replied",
                channel="linkedin",
                payload={"messages": new_messages},
            ))
            await db.flush()

            # Auto-reply unless human has taken over
            if not convo.is_human_override:
                campaign = await db.get(Campaign, prospect.campaign_id)
                if campaign:
                    from app.models.brand_dna import BrandDNA
                    dna = await db.get(BrandDNA, campaign.brand_dna_id)
                    if dna:
                        all_msgs = await db.execute(
                            select(Message)
                            .where(Message.conversation_id == convo.id)
                            .order_by(Message.created_at)
                        )
                        history = [(m.sender, m.body) for m in all_msgs.scalars().all()]

                        generator = ReplyGenerator()
                        reply_text = await generator.generate(history, prospect, dna, campaign)

                        await messenger.send_message(prospect.linkedin_url, reply_text)

                        db.add(Message(
                            conversation_id=convo.id,
                            sender="ai",
                            body=reply_text,
                            is_read=True,
                        ))
                        db.add(OutreachEvent(
                            prospect_id=prospect.id,
                            event_type="follow_up_sent",
                            channel="linkedin",
                            payload={"message": reply_text},
                        ))

            await db.commit()

            # Broadcast to WebSocket
            broadcast_from_worker({
                "type": "new_reply",
                "conversation_id": str(convo.id),
                "prospect_id": str(prospect.id),
                "prospect_name": f"{prospect.first_name or ''} {prospect.last_name or ''}".strip(),
            })

            await asyncio.sleep(random.uniform(5, 15))
