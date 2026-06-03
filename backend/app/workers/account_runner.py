"""
Account Runner — the heart of the LinkedIn automation.

One Celery task opens ONE browser session per LinkedIn account and does
ALL work inside it sequentially:
  1. Browse feed briefly (looks human)
  2. Check which connection requests were accepted
  3. Send today's connection requests (with profile viewing)
  4. Send DMs to newly accepted connections
  5. Check for new replies and auto-reply

The browser opens once and closes once. LinkedIn sees natural browsing
behaviour — not a bot opening a fresh browser for each individual action.
"""
import asyncio
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.account import LinkedInAccount
from app.models.campaign import Campaign, CampaignAccount
from app.models.prospect import Prospect
from app.models.conversation import Conversation, Message
from app.models.outreach_event import OutreachEvent
from app.models.brand_dna import BrandDNA
from app.linkedin.browser import LinkedInBrowser
from app.linkedin.connector import LinkedInConnector
from app.linkedin.messenger import LinkedInMessenger
from app.linkedin.search import LinkedInSearcher
from app.ai.qualification import QualificationEngine
from app.ai.dm_generator import DMGenerator
from app.ai.reply_generator import ReplyGenerator
from app.websocket import broadcast_from_worker
import structlog

log = structlog.get_logger()

BUSINESS_HOUR_START = 8
BUSINESS_HOUR_END   = 18
WARMUP_DAYS         = 14
WARMUP_START_LIMIT  = 3


def _is_business_hours() -> bool:
    now = datetime.now(timezone.utc)
    return BUSINESS_HOUR_START <= now.hour < BUSINESS_HOUR_END


def _warmup_limit(account: LinkedInAccount) -> int:
    if not account.warmup_start_date:
        return account.daily_connection_limit
    days = (datetime.utcnow() - account.warmup_start_date).days
    if days >= WARMUP_DAYS:
        return account.daily_connection_limit
    ramp = WARMUP_START_LIMIT + (account.daily_connection_limit - WARMUP_START_LIMIT) * (days / WARMUP_DAYS)
    return max(WARMUP_START_LIMIT, int(ramp))


def _daily_target(account: LinkedInAccount, campaign_limit: int) -> int:
    effective = min(_warmup_limit(account), campaign_limit)
    return max(1, int(effective * random.uniform(0.75, 1.0)))


# ─── Celery tasks ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.workers.account_runner.run_all_accounts", bind=True, max_retries=2)
def run_all_accounts(self):
    """Triggered once per day — runs every active account sequentially."""
    asyncio.run(_run_all_accounts())


@celery_app.task(name="app.workers.account_runner.run_single_account", bind=True, max_retries=2)
def run_single_account(self, account_id: str):
    """Run one specific account — useful for manual triggers."""
    asyncio.run(_run_single_account(account_id))


# ─── Orchestration ────────────────────────────────────────────────────────────

async def _run_all_accounts():
    if not _is_business_hours():
        log.info("Outside business hours — skipping account runner")
        return

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(LinkedInAccount).where(LinkedInAccount.status == "active")
        )
        accounts = result.scalars().all()

    log.info("Starting account runner", accounts=len(accounts))

    for account in accounts:
        try:
            await _run_single_account(str(account.id))
        except Exception as e:
            log.error("Account runner failed", account=account.email, error=str(e))
        # Gap between accounts — stagger to avoid simultaneous proxy activity
        await asyncio.sleep(random.uniform(120, 300))


async def _run_single_account(account_id: str):
    async with AsyncSessionLocal() as db:
        account = await db.get(LinkedInAccount, account_id)
        if not account or account.status != "active":
            return

        campaigns_result = await db.execute(
            select(Campaign)
            .join(CampaignAccount, CampaignAccount.campaign_id == Campaign.id)
            .where(
                CampaignAccount.account_id == account.id,
                Campaign.status == "active",
            )
        )
        campaigns = campaigns_result.scalars().all()

    if not campaigns:
        log.info("No active campaigns for account", account=account.email)
        return

    log.info("Opening browser session", account=account.email, proxy=account.proxy_host)

    async with LinkedInBrowser(account) as browser:
        page = await browser.new_page()

        if not await browser.ensure_logged_in(page):
            log.warning("Could not log in — skipping", account=account.email)
            return

        # ── 1. Browse feed naturally for a few minutes ─────────────────────
        await _browse_feed(browser, page)

        # ── 2. Check accepted connections ──────────────────────────────────
        await _check_acceptances(browser, page, account)

        # ── 3. Send connection requests ────────────────────────────────────
        for campaign in campaigns:
            await _send_connections(browser, page, account, campaign)

        # ── 4. Send DMs to accepted connections ────────────────────────────
        for campaign in campaigns:
            await _send_dms(browser, page, account, campaign)

        # ── 5. Check replies and auto-reply ────────────────────────────────
        await _check_replies(browser, page, account, campaigns)

    log.info("Browser session complete", account=account.email)


# ─── Step implementations ─────────────────────────────────────────────────────

async def _browse_feed(browser: LinkedInBrowser, page):
    """Spend 2–5 minutes on the feed before doing any actions — looks human."""
    log.info("Browsing feed", account=browser.account.email)
    duration = random.uniform(120, 300)
    end = asyncio.get_event_loop().time() + duration

    while asyncio.get_event_loop().time() < end:
        await browser.human_scroll(page, scrolls=random.randint(2, 5))
        await asyncio.sleep(random.uniform(15, 45))

        if await browser.check_for_detection(page):
            await browser.flag_account("Detection during feed browsing")
            return


async def _check_acceptances(browser: LinkedInBrowser, page, account: LinkedInAccount):
    cutoff = datetime.utcnow() - timedelta(hours=20)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect).where(
                Prospect.account_id == account.id,
                Prospect.status == "connection_sent",
                Prospect.connection_sent_at <= cutoff,
            ).limit(50)
        )
        prospects = result.scalars().all()

        connector = LinkedInConnector(account)
        for prospect in prospects:
            try:
                accepted = await connector.check_connection_accepted_on_page(page, prospect.linkedin_url)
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
                log.error("Acceptance check failed", error=str(e))
            await asyncio.sleep(random.uniform(8, 20))

        await db.commit()


async def _send_connections(browser: LinkedInBrowser, page, account: LinkedInAccount, campaign: Campaign):
    async with AsyncSessionLocal() as db:
        target = _daily_target(account, campaign.connections_per_day)
        already_sent = account.connections_sent_today
        remaining = max(0, target - already_sent)

        if remaining == 0:
            return

        # Find queued prospects for this campaign
        result = await db.execute(
            select(Prospect).where(
                Prospect.campaign_id == campaign.id,
                Prospect.account_id == account.id,
                Prospect.status == "queued",
            ).limit(remaining)
        )
        prospects = result.scalars().all()

        if not prospects:
            # No queued prospects — run ICP finder first if possible
            await _find_prospects(browser, page, account, campaign, db)
            result = await db.execute(
                select(Prospect).where(
                    Prospect.campaign_id == campaign.id,
                    Prospect.account_id == account.id,
                    Prospect.status == "queued",
                ).limit(remaining)
            )
            prospects = result.scalars().all()

        connector = LinkedInConnector(account)
        for prospect in prospects:
            await db.refresh(account)
            if account.status != "active":
                break

            try:
                await connector.send_connection_request_on_page(page, prospect.linkedin_url)
                prospect.status = "connection_sent"
                prospect.connection_sent_at = datetime.utcnow()
                account.connections_sent_today += 1
                db.add(OutreachEvent(
                    prospect_id=prospect.id,
                    event_type="connection_sent",
                    channel="linkedin",
                    payload={"url": prospect.linkedin_url},
                ))
            except Exception as e:
                log.error("Connection send failed", prospect=prospect.linkedin_url, error=str(e))
                if "flagged" in str(e).lower():
                    break

            await asyncio.sleep(random.uniform(20, 60))

        await db.commit()


async def _find_prospects(browser: LinkedInBrowser, page, account: LinkedInAccount, campaign: Campaign, db):
    dna = await db.get(BrandDNA, campaign.brand_dna_id)
    if not dna or dna.processing_status != "ready":
        return

    searcher = LinkedInSearcher(account)
    qual = QualificationEngine()

    try:
        profiles = await searcher.search_icp_on_page(page, dna.icp_description or "", limit=campaign.batch_size * 3)
    except Exception as e:
        log.error("Search failed", error=str(e))
        return

    for profile in profiles:
        existing = await db.execute(
            select(Prospect).where(
                Prospect.linkedin_url == profile["linkedin_url"],
                Prospect.campaign_id == campaign.id,
            )
        )
        if existing.scalar_one_or_none():
            continue

        score, reason = await qual.qualify(profile, dna)
        if score >= dna.qualification_threshold:
            db.add(Prospect(
                campaign_id=campaign.id,
                account_id=account.id,
                linkedin_url=profile["linkedin_url"],
                linkedin_id=profile.get("linkedin_id"),
                first_name=profile.get("first_name"),
                last_name=profile.get("last_name"),
                headline=profile.get("headline"),
                company=profile.get("company"),
                location=profile.get("location"),
                profile_data=profile,
                qualification_score=score,
                qualification_reason=reason,
                status="queued",
            ))

        await asyncio.sleep(random.uniform(1, 3))

    await db.commit()


async def _send_dms(browser: LinkedInBrowser, page, account: LinkedInAccount, campaign: Campaign):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect).where(
                Prospect.campaign_id == campaign.id,
                Prospect.account_id == account.id,
                Prospect.status == "connection_accepted",
            ).limit(account.daily_dm_limit - account.dms_sent_today)
        )
        prospects = result.scalars().all()

        dna = await db.get(BrandDNA, campaign.brand_dna_id)
        if not dna:
            return

        dm_gen = DMGenerator()
        messenger = LinkedInMessenger(account)

        for prospect in prospects:
            if account.dms_sent_today >= account.daily_dm_limit:
                break

            try:
                msg = await dm_gen.generate(prospect=prospect, dna=dna, campaign=campaign)
                await messenger.send_message_on_page(page, prospect.linkedin_url, msg)

                prospect.status = "dm_sent"
                prospect.dm_sent_at = datetime.utcnow()
                account.dms_sent_today += 1

                convo = Conversation(prospect_id=prospect.id, channel="linkedin")
                db.add(convo)
                await db.flush()
                db.add(Message(conversation_id=convo.id, sender="ai", body=msg, is_read=True))
                db.add(OutreachEvent(
                    prospect_id=prospect.id,
                    event_type="dm_sent",
                    channel="linkedin",
                    payload={"message": msg},
                ))
            except Exception as e:
                log.error("DM send failed", prospect=prospect.linkedin_url, error=str(e))

            await asyncio.sleep(random.uniform(45, 120))

        await db.commit()


async def _check_replies(browser: LinkedInBrowser, page, account: LinkedInAccount, campaigns: list):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Prospect).where(
                Prospect.account_id == account.id,
                Prospect.status.in_(["dm_sent", "replied"]),
            ).limit(100)
        )
        prospects = result.scalars().all()

        messenger = LinkedInMessenger(account)
        reply_gen = ReplyGenerator()

        for prospect in prospects:
            try:
                new_msgs = await messenger.check_new_messages_on_page(page, prospect.linkedin_url)
            except Exception as e:
                log.error("Reply check failed", error=str(e))
                continue

            if not new_msgs:
                await asyncio.sleep(random.uniform(3, 8))
                continue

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

            for msg_text in new_msgs:
                db.add(Message(conversation_id=convo.id, sender="prospect", body=msg_text, is_read=False))

            convo.has_unread = True
            prospect.status = "replied"
            prospect.last_reply_at = datetime.utcnow()
            db.add(OutreachEvent(
                prospect_id=prospect.id,
                event_type="dm_replied",
                channel="linkedin",
                payload={"messages": new_msgs},
            ))
            await db.flush()

            if not convo.is_human_override:
                campaign = next((c for c in campaigns if c.id == prospect.campaign_id), None)
                if campaign:
                    dna = await db.get(BrandDNA, campaign.brand_dna_id)
                    if dna:
                        all_msgs = await db.execute(
                            select(Message).where(Message.conversation_id == convo.id).order_by(Message.created_at)
                        )
                        history = [(m.sender, m.body) for m in all_msgs.scalars().all()]
                        try:
                            reply = await reply_gen.generate(history, prospect, dna, campaign)
                            await messenger.send_message_on_page(page, prospect.linkedin_url, reply)
                            db.add(Message(conversation_id=convo.id, sender="ai", body=reply, is_read=True))
                            db.add(OutreachEvent(
                                prospect_id=prospect.id, event_type="follow_up_sent",
                                channel="linkedin", payload={"message": reply},
                            ))
                        except Exception as e:
                            log.error("Auto-reply failed", error=str(e))

            await db.commit()
            broadcast_from_worker({
                "type": "new_reply",
                "conversation_id": str(convo.id),
                "prospect_id": str(prospect.id),
                "prospect_name": f"{prospect.first_name or ''} {prospect.last_name or ''}".strip(),
            })

            await asyncio.sleep(random.uniform(10, 25))
