import asyncio
import random
from app.linkedin.browser import LinkedInBrowser
import structlog

log = structlog.get_logger()


class LinkedInSearcher:
    def __init__(self, account):
        self.account = account

    def _search_url(self, icp_description: str) -> str:
        words = icp_description.split()[:8]
        keywords = "+".join(w for w in words if len(w) > 3)
        return f"https://www.linkedin.com/search/results/people/?keywords={keywords}&origin=GLOBAL_SEARCH_HEADER"

    async def search_icp_on_page(self, page, icp_description: str, limit: int = 30) -> list[dict]:
        """Search using an already-open browser page (used by account_runner)."""
        url = self._search_url(icp_description)
        profiles = []

        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        page_num = 1
        while len(profiles) < limit and page_num <= 5:
            cards = await page.query_selector_all(".reusable-search__result-container")
            for card in cards:
                try:
                    profile = await self._parse_card(card)
                    if profile:
                        profiles.append(profile)
                except Exception:
                    pass
                if len(profiles) >= limit:
                    break

            if len(profiles) < limit:
                next_btn = await page.query_selector("button[aria-label='Next']")
                if next_btn:
                    await next_btn.click()
                    await asyncio.sleep(random.uniform(3, 6))
                    page_num += 1
                else:
                    break

        return profiles

    async def search_icp(self, icp_description: str, limit: int = 30) -> list[dict]:
        """Standalone search — opens its own browser session."""
        async with LinkedInBrowser(self.account) as browser:
            page = await browser.new_page()
            if not await browser.ensure_logged_in(page):
                return []
            return await self.search_icp_on_page(page, icp_description, limit)

    async def _parse_card(self, card) -> dict | None:
        try:
            link_el = await card.query_selector("a.app-aware-link")
            if not link_el:
                return None
            href = await link_el.get_attribute("href") or ""
            if "/in/" not in href:
                return None
            linkedin_url = href.split("?")[0].rstrip("/")

            name_el = await card.query_selector(".entity-result__title-text span[aria-hidden=true]")
            name = (await name_el.inner_text()).strip() if name_el else ""
            parts = name.split(" ", 1)

            headline_el = await card.query_selector(".entity-result__primary-subtitle")
            headline = (await headline_el.inner_text()).strip() if headline_el else ""

            location_el = await card.query_selector(".entity-result__secondary-subtitle")
            location = (await location_el.inner_text()).strip() if location_el else ""

            company = headline.split(" at ")[-1].strip() if " at " in headline else ""

            return {
                "linkedin_url": linkedin_url,
                "first_name": parts[0] if parts else "",
                "last_name": parts[1] if len(parts) > 1 else "",
                "headline": headline,
                "company": company,
                "location": location,
                "profile_data": {},
            }
        except Exception:
            return None
