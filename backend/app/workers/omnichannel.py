import asyncio
import random
from datetime import datetime
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.prospect import Prospect
from app.models.campaign import Campaign
from app.models.conversation import Conversation, Message
from app.models.outreach_event import OutreachEvent
from app.models.unipile_account import UnipileAccount
from app.integrations.unipile import UnipileClient
import structlog

log = structlog.get_logger()


@celery_app.task(name="app.workers.omnichannel.run_omnichannel_followup", bind=True, max_retries=3)
def run_omnichannel_followup(self):
    asyncio.run(_run_omnichannel_followup())


async def _run_omnichannel_followup():
    async with AsyncSessionLocal() as db:
        # Find prospects who replied on LinkedIn and omnichannel is enabled
        result = await db.execute(
            select(Prospect)
            .where(
                Prospect.status == "replied",
                Prospect.enrichment_attempted == False,
            )
            .limit(50)
        )
        prospects = result.scalars().all()

        for prospect in prospects:
            campaign = await db.get(Campaign, prospect.campaign_id)
            if not campaign or not campaign.omnichannel_enabled:
                prospect.enrichment_attempted = True
                continue

            try:
                await _process_omnichannel(db, prospect, campaign)
            except Exception as e:
                log.error("Omnichannel failed", prospect_id=str(prospect.id), error=str(e))

            prospect.enrichment_attempted = True
            await asyncio.sleep(random.uniform(5, 20))

        await db.commit()


async def _process_omnichannel(db, prospect: Prospect, campaign: Campaign):
    client = UnipileClient()

    # Try to enrich email if not already found
    if not prospect.email:
        email = await client.enrich_email(
            first_name=prospect.first_name or "",
            last_name=prospect.last_name or "",
            company=prospect.company or "",
        )
        if email:
            prospect.email = email

    # Get email Unipile account
    email_acct_result = await db.execute(
        select(UnipileAccount).where(UnipileAccount.account_type == "email", UnipileAccount.status == "active")
    )
    email_acct = email_acct_result.scalar_one_or_none()

    if prospect.email and email_acct:
        from app.models.brand_dna import BrandDNA
        dna = await db.get(BrandDNA, campaign.brand_dna_id)
        email_body = f"Hi {prospect.first_name or 'there'},\n\nFollowing up on our LinkedIn conversation — wanted to reach out here too in case this is easier.\n\n{campaign.cta_text or ''}\n\n{campaign.booking_link or ''}"

        await client.send_email(
            account_id=email_acct.external_account_id,
            to_email=prospect.email,
            subject="Following up",
            body=email_body,
        )

        # Create email conversation
        convo = Conversation(prospect_id=prospect.id, channel="email")
        db.add(convo)
        await db.flush()
        db.add(Message(conversation_id=convo.id, sender="ai", body=email_body, is_read=True))
        db.add(OutreachEvent(
            prospect_id=prospect.id,
            event_type="email_sent",
            channel="email",
            payload={"to": prospect.email},
        ))

    # WhatsApp if phone available
    if prospect.phone:
        wa_result = await db.execute(
            select(UnipileAccount).where(UnipileAccount.account_type == "whatsapp", UnipileAccount.status == "active")
        )
        wa_acct = wa_result.scalar_one_or_none()
        if wa_acct:
            wa_msg = f"Hi {prospect.first_name or 'there'}, following up from LinkedIn! {campaign.cta_text or ''}"
            await client.send_whatsapp(
                account_id=wa_acct.external_account_id,
                to_phone=prospect.phone,
                message=wa_msg,
            )
            db.add(OutreachEvent(
                prospect_id=prospect.id,
                event_type="whatsapp_sent",
                channel="whatsapp",
                payload={"to": prospect.phone},
            ))
