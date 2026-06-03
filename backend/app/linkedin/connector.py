import asyncio
import random
from app.linkedin.browser import LinkedInBrowser
import structlog

log = structlog.get_logger()


class LinkedInConnector:
    def __init__(self, account):
        self.account = account

    async def send_connection_request_on_page(self, page, linkedin_url: str, note: str = None):
        """Send a connection request using an already-open browser page."""
        await page.goto(linkedin_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(3, 6))

        # Read profile naturally before connecting
        from app.linkedin.browser import LinkedInBrowser as _B
        # Create a temporary browser-like object just for scroll/detection helpers
        class _Ctx:
            async def check_for_detection(self, page):
                from app.linkedin.browser import _DETECTION_URLS, _DETECTION_TEXTS
                url = page.url.lower()
                if any(f in url for f in _DETECTION_URLS):
                    return True
                try:
                    content = (await page.content()).lower()
                    return any(t in content for t in _DETECTION_TEXTS)
                except Exception:
                    return False
            async def human_scroll(self, page, scrolls=3):
                for _ in range(scrolls):
                    await page.mouse.wheel(0, random.randint(200, 500))
                    await asyncio.sleep(random.uniform(0.8, 2.0))

        ctx = _Ctx()

        if await ctx.check_for_detection(page):
            raise Exception("Detection triggered on profile visit — flagged")

        # Scroll through profile like a human reading it
        await ctx.human_scroll(page, scrolls=random.randint(3, 6))
        await asyncio.sleep(random.uniform(12, 28))
        await ctx.human_scroll(page, scrolls=random.randint(1, 3))
        await asyncio.sleep(random.uniform(5, 15))

        await page.evaluate("window.scrollTo(0, 0)")
        await asyncio.sleep(random.uniform(1, 2))

        connect_btn = await page.query_selector("button:has-text('Connect')")
        if not connect_btn:
            more_btn = await page.query_selector("button:has-text('More')")
            if more_btn:
                await more_btn.click()
                await asyncio.sleep(random.uniform(0.8, 1.5))
                connect_btn = await page.query_selector("div[aria-label*='Connect']")

        if not connect_btn:
            raise Exception("Connect button not found")

        await connect_btn.click()
        await asyncio.sleep(random.uniform(1, 2))

        if note:
            add_note_btn = await page.query_selector("button:has-text('Add a note')")
            if add_note_btn:
                await add_note_btn.click()
                await asyncio.sleep(random.uniform(0.5, 1.0))
                note_area = await page.query_selector("textarea[name='message']")
                if note_area:
                    for char in note:
                        await page.keyboard.type(char, delay=random.randint(40, 100))
                await asyncio.sleep(0.5)

        send_btn = await page.query_selector("button:has-text('Send')")
        if send_btn:
            await send_btn.click()
            await asyncio.sleep(random.uniform(2, 4))
            log.info("Connection request sent", url=linkedin_url)
        else:
            raise Exception("Send button not found")

    async def check_connection_accepted_on_page(self, page, linkedin_url: str) -> bool:
        """Check acceptance using an already-open browser page."""
        await page.goto(linkedin_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))
        msg_btn = await page.query_selector("button:has-text('Message')")
        return msg_btn is not None

    async def withdraw_connection_request_on_page(self, page, linkedin_url: str) -> bool:
        """Withdraw a pending connection using an already-open page."""
        await page.goto(linkedin_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        pending_btn = await page.query_selector("button:has-text('Pending')")
        if not pending_btn:
            return False

        await pending_btn.click()
        await asyncio.sleep(random.uniform(0.8, 1.5))

        withdraw_span = await page.query_selector("span:has-text('Withdraw')")
        if withdraw_span:
            await withdraw_span.click()
            await asyncio.sleep(random.uniform(1, 2))
            confirm_btn = await page.query_selector("button:has-text('Withdraw')")
            if confirm_btn:
                await confirm_btn.click()
                await asyncio.sleep(random.uniform(1, 2))
                return True
        return False

    # ── Standalone methods (open their own browser — for legacy callers) ───────

    async def send_connection_request(self, linkedin_url: str, note: str = None):
        async with LinkedInBrowser(self.account) as browser:
            page = await browser.new_page()
            if not await browser.ensure_logged_in(page):
                raise Exception("Not logged in")
            await self.send_connection_request_on_page(page, linkedin_url, note)

    async def check_connection_accepted(self, linkedin_url: str) -> bool:
        async with LinkedInBrowser(self.account) as browser:
            page = await browser.new_page()
            if not await browser.ensure_logged_in(page):
                return False
            return await self.check_connection_accepted_on_page(page, linkedin_url)
