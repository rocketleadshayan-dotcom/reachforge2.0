"""
LinkedInBrowser uses Playwright's launch_persistent_context so each account
gets a real Chrome profile stored on disk. LinkedIn sees the same browser
fingerprint every single run — no repeated logins, no suspicious "new browser"
events. Login happens exactly once (first connect); after that the profile
remembers the session indefinitely.
"""
import asyncio
import random
from pathlib import Path
from playwright.async_api import async_playwright, BrowserContext, Page
from app.security import decrypt
import structlog

log = structlog.get_logger()

PROFILES_DIR = Path("profiles")
PROFILES_DIR.mkdir(parents=True, exist_ok=True)

_VIEWPORTS = [
    {"width": 1280, "height": 800},
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1920, "height": 1080},
]

# Each account always uses the same user agent (stored with the profile)
# We pick one at account-creation time by seeding from the account email
def _user_agent_for(email: str) -> str:
    agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    ]
    return agents[hash(email) % len(agents)]

_DETECTION_URLS  = ["checkpoint", "challenge", "security", "unusual", "verify", "captcha"]
_DETECTION_TEXTS = [
    "verify your identity", "security check", "unusual activity",
    "let's do a quick security check", "we need to verify",
]


class LinkedInBrowser:
    """
    Async context manager that opens a persistent Chrome profile for one account.
    The profile lives at profiles/{account_id}/ and persists cookies, localStorage,
    cache — everything. After the first login it never needs to log in again.

    Always opens through the account's dedicated proxy.
    """

    def __init__(self, account):
        self.account = account
        self.profile_dir = PROFILES_DIR / str(account.id)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = None
        self._context: BrowserContext | None = None

    def _proxy_config(self) -> dict | None:
        if not getattr(self.account, "proxy_host", None):
            return None
        proxy = {"server": f"http://{self.account.proxy_host}:{self.account.proxy_port}"}
        if self.account.proxy_username:
            proxy["username"] = self.account.proxy_username
        if getattr(self.account, "proxy_password_encrypted", None):
            proxy["password"] = decrypt(self.account.proxy_password_encrypted)
        return proxy

    async def __aenter__(self) -> "LinkedInBrowser":
        self._playwright = await async_playwright().start()
        proxy = self._proxy_config()

        ctx_args = {
            "headless": True,
            "user_agent": _user_agent_for(self.account.email),
            "viewport": _VIEWPORTS[hash(self.account.email) % len(_VIEWPORTS)],
            "locale": "en-US",
            "timezone_id": "America/New_York",
            "extra_http_headers": {"Accept-Language": "en-US,en;q=0.9"},
            "args": [
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--disable-infobars",
            ],
        }
        if proxy:
            ctx_args["proxy"] = proxy

        # persistent_context = real Chrome profile — login happens once ever
        self._context = await self._playwright.chromium.launch_persistent_context(
            str(self.profile_dir),
            **ctx_args,
        )

        await self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins',   { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
            window.chrome = { runtime: {} };
        """)

        return self

    async def __aexit__(self, *args):
        if self._context:
            await self._context.close()
        if self._playwright:
            await self._playwright.stop()

    async def new_page(self) -> Page:
        return await self._context.new_page()

    def _is_on_feed(self, url: str) -> bool:
        path = url.split("?")[0].split("#")[0]
        return "/feed" in path and "login" not in path

    async def check_for_detection(self, page: Page) -> bool:
        url = page.url.lower()
        if any(f in url for f in _DETECTION_URLS):
            return True
        try:
            content = (await page.content()).lower()
            return any(t in content for t in _DETECTION_TEXTS)
        except Exception:
            return False

    async def flag_account(self, reason: str):
        try:
            from app.database import AsyncSessionLocal
            from app.models.account import LinkedInAccount
            async with AsyncSessionLocal() as db:
                acct = await db.get(LinkedInAccount, self.account.id)
                if acct:
                    acct.status = "flagged"
                    acct.last_error = reason
                    await db.commit()
            log.warning("Account flagged", account=self.account.email, reason=reason)
        except Exception as e:
            log.error("Failed to flag account", error=str(e))

    async def human_scroll(self, page: Page, scrolls: int = 3):
        for _ in range(scrolls):
            await page.mouse.wheel(0, random.randint(200, 500))
            await asyncio.sleep(random.uniform(0.8, 2.0))

    async def ensure_logged_in(self, page: Page) -> bool:
        """
        With persistent profiles, this almost always returns True immediately
        because the profile already has valid cookies. A real login only happens
        on the very first run, or after a rare session invalidation.
        """
        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        if await self.check_for_detection(page):
            await self.flag_account("Security check — complete it manually on LinkedIn.com then click Reconnect")
            return False

        if self._is_on_feed(page.url):
            log.info("Already logged in via persistent profile", account=self.account.email)
            return True

        # First-time login (or rare session invalidation) — use stored password
        if not getattr(self.account, "password_encrypted", None):
            await self.flag_account("Session ended and no password stored — reconnect the account")
            return False

        log.info("First login through proxy", account=self.account.email, proxy=self.account.proxy_host)
        await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(1, 2))

        password = decrypt(self.account.password_encrypted)

        await page.click("#username")
        await asyncio.sleep(random.uniform(0.4, 0.8))
        for char in self.account.email:
            await page.keyboard.type(char, delay=random.randint(60, 160))
        await asyncio.sleep(random.uniform(0.6, 1.2))

        await page.click("#password")
        await asyncio.sleep(random.uniform(0.3, 0.7))
        for char in password:
            await page.keyboard.type(char, delay=random.randint(60, 160))
        await asyncio.sleep(random.uniform(0.6, 1.2))

        await page.click("button[type=submit]")
        await page.wait_for_load_state("domcontentloaded", timeout=15000)
        await asyncio.sleep(random.uniform(3, 6))

        final_url = page.url

        if await self.check_for_detection(page):
            await self.flag_account("Security checkpoint after login — complete it on LinkedIn.com then Reconnect")
            return False

        if "linkedin.com" in final_url and "login" not in final_url and "authwall" not in final_url:
            log.info("First login successful, profile saved", account=self.account.email)
            return True

        if "login" in final_url:
            await self.flag_account("Wrong email or password — update credentials and Reconnect")
        return False
