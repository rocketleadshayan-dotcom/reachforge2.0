import asyncio
import random
from app.linkedin.browser import LinkedInBrowser
import structlog

log = structlog.get_logger()


class LinkedInMessenger:
    def __init__(self, account):
        self.account = account

    async def send_message_on_page(self, page, linkedin_url: str, message: str):
        """Send a DM using an already-open browser page."""
        await page.goto(linkedin_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        msg_btn = await page.query_selector("button:has-text('Message')")
        if not msg_btn:
            raise Exception("Message button not found — not connected?")

        await msg_btn.click()
        await asyncio.sleep(random.uniform(1, 2))

        msg_box = await page.query_selector(".msg-form__contenteditable")
        if not msg_box:
            raise Exception("Message input not found")

        await msg_box.click()
        for char in message:
            await msg_box.type(char, delay=random.randint(30, 80))

        await asyncio.sleep(random.uniform(1, 2))

        send_btn = await page.query_selector("button.msg-form__send-button")
        if not send_btn:
            send_btn = await page.query_selector("button:has-text('Send')")

        if send_btn:
            await send_btn.click()
            await asyncio.sleep(random.uniform(1, 3))
            log.info("Message sent", url=linkedin_url[:50])
        else:
            raise Exception("Send button not found")

    async def check_new_messages_on_page(self, page, linkedin_url: str) -> list[str]:
        """Check for new messages using an already-open browser page."""
        await page.goto("https://www.linkedin.com/messaging/", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        linkedin_id = linkedin_url.rstrip("/").split("/")[-1]
        threads = await page.query_selector_all(".msg-conversation-listitem")
        new_messages = []

        for thread in threads[:20]:
            try:
                link = await thread.query_selector("a")
                href = await link.get_attribute("href") if link else ""
                if linkedin_id not in (href or ""):
                    continue

                badge = await thread.query_selector(".notification-badge")
                if not badge:
                    continue

                await thread.click()
                await asyncio.sleep(random.uniform(1, 2))

                msg_els = await page.query_selector_all(".msg-s-message-list__event")
                for el in msg_els[-5:]:
                    sender_el = await el.query_selector(".msg-s-message-group__name")
                    if sender_el:
                        sender_name = (await sender_el.inner_text()).strip()
                        if sender_name and "you" not in sender_name.lower():
                            body_el = await el.query_selector(".msg-s-event-listitem__body")
                            if body_el:
                                text = (await body_el.inner_text()).strip()
                                if text:
                                    new_messages.append(text)
                break
            except Exception:
                continue

        return new_messages

    # ── Standalone methods (open their own browser — for legacy callers) ───────

    async def send_message(self, linkedin_url: str, message: str):
        async with LinkedInBrowser(self.account) as browser:
            page = await browser.new_page()
            if not await browser.ensure_logged_in(page):
                raise Exception("Not logged in")
            await self.send_message_on_page(page, linkedin_url, message)

    async def check_new_messages(self, linkedin_url: str) -> list[str]:
        async with LinkedInBrowser(self.account) as browser:
            page = await browser.new_page()
            if not await browser.ensure_logged_in(page):
                return []
            return await self.check_new_messages_on_page(page, linkedin_url)
