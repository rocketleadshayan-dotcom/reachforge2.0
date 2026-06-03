import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.brand_dna import BrandDNA
from ai.insights import generate_insights

log = structlog.get_logger()


async def process_brand_dna(dna_id: str):
    """Background task: scrape website + generate AI insights."""
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(BrandDNA).where(BrandDNA.id == dna_id))
        dna = result.scalar_one_or_none()
        if not dna:
            return

        dna.processing_status = "processing"
        await db.commit()

        try:
            if dna.website_url:
                content = await _scrape_website(dna.website_url)
                if content:
                    dna.scraped_website_content = content

            insights = await generate_insights(dna)
            if insights:
                dna.ai_insights = insights

            dna.processing_status = "ready"
        except Exception as e:
            log.error("Brand DNA processing failed", dna_id=dna_id, error=str(e))
            dna.processing_status = "error"
            dna.processing_error = str(e)

        await db.commit()


async def _scrape_website(url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(resp.text, "lxml")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text(separator=" ", strip=True)
            return text[:8000]
    except Exception as e:
        log.warning("Website scrape failed", url=url, error=str(e))
        return ""
