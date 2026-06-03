"""
Withdraws stale pending connection requests older than STALE_DAYS.
Too many pending requests (>200) is a LinkedIn flag — this keeps the queue clean.
Runs once per week via Celery Beat.
"""
import asyncio
import random
from datetime import datetime, timedelta
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.prospect import Prospect
from app.models.account import LinkedInAccount
from app.models.outreach_event import OutreachEvent
from app.linkedin.connector import LinkedInConnector
import structlog

log = structlog.get_logger()

STALE_DAYS = 21  # withdraw requests unanswered after 3 weeks


@celery_app.task(name="app.workers.connection_cleanup.run_connection_cleanup", bind=True, max_retries=2)
def run_connection_cleanup(self):
    asyncio.run(_run_connection_cleanup())


async def _run_connection_cleanup():
    cutoff = datetime.utcnow() - timedelta(days=STALE_DAYS)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect)
            .where(
                Prospect.status == "connection_sent",
                Prospect.connection_sent_at <= cutoff,
            )
            .limit(50)
        )
        stale_prospects = result.scalars().all()

        if not stale_prospects:
            log.info("No stale connection requests to withdraw")
            return

        log.info("Withdrawing stale connections", count=len(stale_prospects))

        account_connectors: dict = {}
        withdrawn = 0

        for prospect in stale_prospects:
            account_id = str(prospect.account_id)
            if account_id not in account_connectors:
                account = await db.get(LinkedInAccount, prospect.account_id)
                if not account or account.status != "active":
                    continue
                account_connectors[account_id] = account

            account = account_connectors[account_id]

            try:
                connector = LinkedInConnector(account)
                success = await connector.withdraw_connection_request(prospect.linkedin_url)
                if success:
                    prospect.status = "queued"  # back to queue so it can be retried later
                    prospect.connection_sent_at = None
                    db.add(OutreachEvent(
                        prospect_id=prospect.id,
                        event_type="connection_withdrawn",
                        channel="linkedin",
                        payload={"reason": f"stale after {STALE_DAYS} days"},
                    ))
                    withdrawn += 1
            except Exception as e:
                log.error("Withdraw failed", prospect_id=str(prospect.id), error=str(e))

            await asyncio.sleep(random.uniform(10, 25))

        await db.commit()
        log.info("Cleanup done", withdrawn=withdrawn, total=len(stale_prospects))
