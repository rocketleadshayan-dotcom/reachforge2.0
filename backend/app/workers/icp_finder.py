import asyncio
import random
from datetime import datetime
from celery import shared_task
from sqlalchemy import select
from app.workers.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.campaign import Campaign, CampaignAccount
from app.models.account import LinkedInAccount
from app.models.brand_dna import BrandDNA
from app.models.prospect import Prospect
from app.linkedin.search import LinkedInSearcher
from app.ai.qualification import QualificationEngine
import structlog

log = structlog.get_logger()

BUSINESS_HOUR_START = 8
BUSINESS_HOUR_END = 18


def _is_business_hours() -> bool:
    from datetime import timezone
    now = datetime.now(timezone.utc)
    return BUSINESS_HOUR_START <= now.hour < BUSINESS_HOUR_END


@celery_app.task(name="app.workers.icp_finder.run_icp_finder", bind=True, max_retries=3)
def run_icp_finder(self):
    asyncio.run(_run_icp_finder())


async def _run_icp_finder():
    if not _is_business_hours():
        log.info("Outside business hours, skipping ICP finder")
        return
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Campaign).where(Campaign.status == "active"))
        campaigns = result.scalars().all()

        for campaign in campaigns:
            try:
                await _process_campaign(db, campaign)
            except Exception as e:
                log.error("ICP finder failed for campaign", campaign_id=str(campaign.id), error=str(e))


async def _process_campaign(db, campaign: Campaign):
    dna_result = await db.get(BrandDNA, campaign.brand_dna_id)
    if not dna_result or dna_result.processing_status != "ready":
        return

    ca_result = await db.execute(
        select(CampaignAccount).where(CampaignAccount.campaign_id == campaign.id)
    )
    campaign_accounts = ca_result.scalars().all()

    for ca in campaign_accounts:
        account = await db.get(LinkedInAccount, ca.account_id)
        if not account or account.status != "active":
            continue

        await _find_prospects_for_account(db, campaign, dna_result, account)
        # Randomized delay between accounts to avoid pattern detection
        await asyncio.sleep(random.uniform(30, 90))


async def _find_prospects_for_account(db, campaign, dna: BrandDNA, account: LinkedInAccount):
    searcher = LinkedInSearcher(account)
    qual_engine = QualificationEngine()

    try:
        profiles = await searcher.search_icp(dna.icp_description or "", limit=campaign.batch_size * 3)
    except Exception as e:
        log.error("LinkedIn search failed", account_id=str(account.id), error=str(e))
        account.last_error = str(e)
        await db.commit()
        return

    qualified_count = 0
    for profile in profiles:
        # Deduplicate
        existing = await db.execute(
            select(Prospect).where(
                Prospect.linkedin_url == profile["linkedin_url"],
                Prospect.campaign_id == campaign.id,
            )
        )
        if existing.scalar_one_or_none():
            continue

        score, reason = await qual_engine.qualify(profile, dna)
        if score >= dna.qualification_threshold:
            prospect = Prospect(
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
            )
            db.add(prospect)
            qualified_count += 1

        await asyncio.sleep(random.uniform(1, 3))

    await db.commit()
    log.info("ICP finder complete", account=account.email, qualified=qualified_count)
