import asyncio
import random
from datetime import datetime, date, timezone, timedelta
from celery import shared_task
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

BUSINESS_HOUR_START = 8   # 8am UTC
BUSINESS_HOUR_END = 18    # 6pm UTC
WARMUP_DAYS = 14          # ramp over 14 days
WARMUP_START_LIMIT = 3    # start at 3/day


def _is_business_hours() -> bool:
    now = datetime.now(timezone.utc)
    return BUSINESS_HOUR_START <= now.hour < BUSINESS_HOUR_END


def _warmup_limit(account: LinkedInAccount) -> int:
    """Compute effective daily connection limit based on warm-up progress."""
    if not account.warmup_start_date:
        return account.daily_connection_limit

    days_since = (datetime.utcnow() - account.warmup_start_date).days
    if days_since >= WARMUP_DAYS:
        return account.daily_connection_limit

    # Linear ramp: 3 → daily_connection_limit over WARMUP_DAYS days
    ramp = WARMUP_START_LIMIT + (account.daily_connection_limit - WARMUP_START_LIMIT) * (days_since / WARMUP_DAYS)
    return max(WARMUP_START_LIMIT, int(ramp))


def _randomize_limit(limit: int) -> int:
    """Send 75–100% of the computed limit so it never looks exactly the same each day."""
    return max(1, int(limit * random.uniform(0.75, 1.0)))


@celery_app.task(name="app.workers.connection_sender.run_connection_sender", bind=True, max_retries=3)
def run_connection_sender(self):
    asyncio.run(_run_connection_sender())


@celery_app.task(name="app.workers.connection_sender.reset_daily_counters")
def reset_daily_counters():
    asyncio.run(_reset_daily_counters())


async def _reset_daily_counters():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(LinkedInAccount))
        accounts = result.scalars().all()
        for account in accounts:
            account.connections_sent_today = 0
            account.dms_sent_today = 0
            account.last_reset_date = datetime.utcnow()
        await db.commit()
        log.info("Daily counters reset", accounts=len(accounts))


async def _run_connection_sender():
    if not _is_business_hours():
        log.info("Outside business hours, skipping connection sender")
        return

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Campaign).where(Campaign.status == "active"))
        campaigns = result.scalars().all()

        for campaign in campaigns:
            ca_result = await db.execute(
                select(CampaignAccount).where(CampaignAccount.campaign_id == campaign.id)
            )
            for ca in ca_result.scalars().all():
                account = await db.get(LinkedInAccount, ca.account_id)
                if not account or account.status != "active":
                    continue

                effective_limit = _warmup_limit(account)
                daily_target = _randomize_limit(
                    min(effective_limit, campaign.connections_per_day)
                )

                if account.connections_sent_today >= daily_target:
                    continue

                remaining = daily_target - account.connections_sent_today
                log.info(
                    "Connection sender running",
                    account=account.email,
                    warmup_limit=effective_limit,
                    daily_target=daily_target,
                    remaining=remaining,
                )
                await _send_connections(db, campaign, account, remaining)
                await asyncio.sleep(random.uniform(60, 180))


async def _send_connections(db, campaign, account: LinkedInAccount, limit: int):
    queued_result = await db.execute(
        select(Prospect)
        .where(
            Prospect.campaign_id == campaign.id,
            Prospect.account_id == account.id,
            Prospect.status == "queued",
        )
        .limit(limit)
    )
    prospects = queued_result.scalars().all()

    connector = LinkedInConnector(account)
    sent = 0
    for prospect in prospects:
        # Re-check account hasn't been flagged mid-session
        await db.refresh(account)
        if account.status != "active":
            log.warning("Account flagged mid-session, stopping", account=account.email)
            break

        try:
            await connector.send_connection_request(prospect.linkedin_url)
            prospect.status = "connection_sent"
            prospect.connection_sent_at = datetime.utcnow()
            account.connections_sent_today += 1

            db.add(OutreachEvent(
                prospect_id=prospect.id,
                event_type="connection_sent",
                channel="linkedin",
                payload={"linkedin_url": prospect.linkedin_url},
            ))
            sent += 1
        except Exception as e:
            log.error("Connection send failed", prospect_id=str(prospect.id), error=str(e))
            if "flagged" in str(e).lower() or "detection" in str(e).lower():
                break  # stop immediately if flagged
            db.add(OutreachEvent(
                prospect_id=prospect.id,
                event_type="connection_send_error",
                channel="linkedin",
                payload={"error": str(e)},
            ))

        await asyncio.sleep(random.uniform(15, 45))

    await db.commit()
    log.info("Connections sent", account=account.email, sent=sent)
