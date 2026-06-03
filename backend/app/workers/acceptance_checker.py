import asyncio
import random
from datetime import datetime, timedelta
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.campaign import Campaign, CampaignAccount
from app.models.account import LinkedInAccount
from app.models.prospect import Prospect
from app.models.outreach_event import OutreachEvent
from app.linkedin.connector import LinkedInConnector
import structlog

log = structlog.get_logger()


@celery_app.task(name="app.workers.acceptance_checker.run_acceptance_checker", bind=True, max_retries=3)
def run_acceptance_checker(self):
    asyncio.run(_run_acceptance_checker())


async def _run_acceptance_checker():
    async with AsyncSessionLocal() as db:
        # Prospects whose connection was sent >= 20 hours ago and still pending
        cutoff = datetime.utcnow() - timedelta(hours=20)
        result = await db.execute(
            select(Prospect)
            .where(
                Prospect.status == "connection_sent",
                Prospect.connection_sent_at <= cutoff,
            )
            .limit(100)
        )
        prospects = result.scalars().all()

        accounts_seen: dict = {}
        for prospect in prospects:
            account_id = str(prospect.account_id)
            if account_id not in accounts_seen:
                account = await db.get(LinkedInAccount, prospect.account_id)
                if not account or account.status != "active":
                    continue
                accounts_seen[account_id] = LinkedInConnector(account)

            connector = accounts_seen[account_id]
            try:
                accepted = await connector.check_connection_accepted(prospect.linkedin_url)
                if accepted:
                    prospect.status = "connection_accepted"
                    prospect.connection_accepted_at = datetime.utcnow()
                    db.add(OutreachEvent(
                        prospect_id=prospect.id,
                        event_type="connection_accepted",
                        channel="linkedin",
                        payload={},
                    ))
                    log.info("Connection accepted", prospect=prospect.linkedin_url)
            except Exception as e:
                log.error("Acceptance check failed", prospect_id=str(prospect.id), error=str(e))

            await asyncio.sleep(random.uniform(5, 15))

        await db.commit()
