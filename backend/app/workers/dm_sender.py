import asyncio
import random
from datetime import datetime
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.campaign import Campaign
from app.models.account import LinkedInAccount
from app.models.prospect import Prospect
from app.models.outreach_event import OutreachEvent
from app.models.conversation import Conversation, Message
from app.linkedin.messenger import LinkedInMessenger
from app.ai.dm_generator import DMGenerator
import structlog

log = structlog.get_logger()


@celery_app.task(name="app.workers.dm_sender.run_dm_sender", bind=True, max_retries=3)
def run_dm_sender(self):
    asyncio.run(_run_dm_sender())


async def _run_dm_sender():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect)
            .where(Prospect.status == "connection_accepted")
            .limit(50)
        )
        prospects = result.scalars().all()

        for prospect in prospects:
            account = await db.get(LinkedInAccount, prospect.account_id)
            if not account or account.status != "active":
                continue
            if account.dms_sent_today >= account.daily_dm_limit:
                continue

            campaign = await db.get(Campaign, prospect.campaign_id)
            if not campaign or campaign.status != "active":
                continue

            try:
                await _send_dm(db, prospect, account, campaign)
            except Exception as e:
                log.error("DM send failed", prospect_id=str(prospect.id), error=str(e))

            await asyncio.sleep(random.uniform(30, 90))


async def _send_dm(db, prospect: Prospect, account: LinkedInAccount, campaign: Campaign):
    from app.models.brand_dna import BrandDNA
    dna = await db.get(BrandDNA, campaign.brand_dna_id)
    if not dna:
        return

    generator = DMGenerator()
    message_text = await generator.generate(
        prospect=prospect,
        dna=dna,
        campaign=campaign,
    )

    messenger = LinkedInMessenger(account)
    await messenger.send_message(prospect.linkedin_url, message_text)

    prospect.status = "dm_sent"
    prospect.dm_sent_at = datetime.utcnow()
    account.dms_sent_today += 1

    # Create conversation record
    convo = Conversation(
        prospect_id=prospect.id,
        channel="linkedin",
    )
    db.add(convo)
    await db.flush()

    db.add(Message(
        conversation_id=convo.id,
        sender="ai",
        body=message_text,
        is_read=True,
    ))

    db.add(OutreachEvent(
        prospect_id=prospect.id,
        event_type="dm_sent",
        channel="linkedin",
        payload={"message": message_text},
    ))

    await db.commit()
    log.info("DM sent", prospect=prospect.linkedin_url, account=account.email)
