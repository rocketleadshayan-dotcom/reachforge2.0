"""
Keeps LinkedIn sessions alive by briefly visiting the feed every 3 days.
Playwright saves the updated storage state after each visit, refreshing
all session cookies automatically. Without this, sessions die after ~30 days
of inactivity.
"""
import asyncio
import random
from datetime import datetime, timedelta
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.account import LinkedInAccount
from app.linkedin.browser import LinkedInBrowser
import structlog

log = structlog.get_logger()

KEEPALIVE_INTERVAL_DAYS = 3


@celery_app.task(name="app.workers.session_keepalive.run_session_keepalive", bind=True, max_retries=2)
def run_session_keepalive(self):
    asyncio.run(_run_keepalive())


async def _run_keepalive():
    cutoff = datetime.utcnow() - timedelta(days=KEEPALIVE_INTERVAL_DAYS)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(LinkedInAccount).where(
                LinkedInAccount.status == "active",
            )
        )
        accounts = result.scalars().all()

        for account in accounts:
            # Only touch accounts that haven't been used recently
            last_activity = account.updated_at or account.created_at
            if last_activity and last_activity > cutoff:
                continue  # recently active — no keepalive needed

            log.info("Running session keepalive", account=account.email)
            try:
                alive = await _touch_session(account)
                if alive:
                    account.last_error = None
                    log.info("Session keepalive OK", account=account.email)
                else:
                    account.status = "flagged"
                    account.last_error = "Session expired — go to Accounts and click Refresh Cookie"
                    log.warning("Session expired during keepalive", account=account.email)
            except Exception as e:
                log.error("Keepalive failed", account=account.email, error=str(e))

            await db.commit()
            await asyncio.sleep(random.uniform(30, 90))


async def _touch_session(account: LinkedInAccount) -> bool:
    """Navigate to LinkedIn feed briefly and save the refreshed session."""
    async with LinkedInBrowser(account) as browser:
        page = await browser.new_page()

        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(3, 6))

        if await browser.check_for_detection(page):
            return False

        if not browser._is_on_feed(page.url):
            return False

        # Scroll a little to look human and trigger session refresh
        await browser.human_scroll(page, scrolls=random.randint(2, 4))
        await asyncio.sleep(random.uniform(5, 12))

        return True
