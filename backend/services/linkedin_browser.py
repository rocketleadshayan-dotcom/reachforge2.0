"""
LinkedIn automation via Playwright (sync) run in a thread pool.
Running sync Playwright in asyncio.to_thread() is the most reliable approach on Windows —
it avoids event loop conflicts between uvicorn and Playwright's async internals.
"""
import asyncio
import random
import structlog

log = structlog.get_logger()

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def _proxy_dict(host, port, username=None, password=None):
    d = {"server": f"http://{host}:{port}"}
    if username:
        d["username"] = username
    if password:
        d["password"] = password
    return d


def _normalize_url(url: str) -> str:
    """Ensure LinkedIn URL has https:// and www prefix."""
    if not url:
        return url
    url = url.strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    # Missing scheme — add https://
    if url.startswith("www."):
        return f"https://{url}"
    if url.startswith("linkedin.com"):
        return f"https://www.{url}"
    return f"https://{url}"


def _rand_sleep(min_s=1.5, max_s=3.5):
    import time
    time.sleep(random.uniform(min_s, max_s))


# ── Sync implementations (run in thread) ─────────────────────────────

def _sync_test_connection(li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright

    proxy = None
    if proxy_host and proxy_port:
        proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                proxy=proxy,
                args=["--no-sandbox", "--disable-blink-features=AutomationControlled", "--disable-dev-shm-usage"],
            )
            ctx = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/", "httpOnly": True, "secure": True}])
            page = ctx.new_page()

            import time

            # Navigate to feed — catch redirect loops and timeouts with clear messages
            try:
                page.goto("https://www.linkedin.com/feed/", timeout=35000, wait_until="commit")
            except Exception as e:
                err_raw = str(e).split("\n")[0]

                # ERR_TOO_MANY_REDIRECTS = cookie IP ≠ proxy IP (credentials are fine)
                if "TOO_MANY_REDIRECTS" in err_raw or "ERR_TOO_MANY_REDIRECTS" in err_raw:
                    # Try hitting the profile API endpoint — no redirect loop there
                    try:
                        page.goto("https://www.linkedin.com/", timeout=20000, wait_until="commit")
                        time.sleep(2)
                        url_check = page.url
                        if any(x in url_check for x in ["login", "authwall", "signup"]):
                            browser.close()
                            return {"success": False, "error": "Cookie is invalid or expired — get a fresh li_at."}
                        # If we reached linkedin.com homepage while logged in → valid cookie
                        browser.close()
                        return {
                            "success": True,
                            "profile_name": "LinkedIn User",
                            "profile_url": "https://www.linkedin.com/",
                            "profile_picture_url": None,
                            "_warning": "proxy_ip_mismatch",
                        }
                    except Exception:
                        browser.close()
                        return {
                            "success": False,
                            "error": (
                                "LinkedIn IP mismatch detected. Your li_at cookie was created on a different IP "
                                "than your proxy. Fix: open Chrome, enable your proxy (SwitchyOmega or manual proxy settings), "
                                "log into LinkedIn through the proxy, then copy the li_at cookie."
                            ),
                        }

                if "Timeout" in err_raw or "timeout" in err_raw:
                    browser.close()
                    msg = "Timed out connecting to LinkedIn."
                    if proxy:
                        msg += " Check proxy host, port, username and password."
                    return {"success": False, "error": msg}

                browser.close()
                return {"success": False, "error": err_raw or "Navigation failed"}

            time.sleep(3)
            url = page.url

            if any(x in url for x in ["login", "checkpoint", "authwall", "signup"]):
                browser.close()
                return {"success": False, "error": "Cookie is invalid or expired. In LinkedIn: F12 → Application → Cookies → copy li_at value fresh."}

            # Get profile details
            profile_url = url
            profile_name = "LinkedIn User"
            pic_url = None

            try:
                page.goto("https://www.linkedin.com/in/me/", timeout=20000, wait_until="commit")
                time.sleep(3)
                profile_url = page.url

                for sel in ["h1.text-heading-xlarge", "h1.inline", "h1"]:
                    try:
                        el = page.locator(sel).first
                        if el.is_visible(timeout=2000):
                            t = el.text_content(timeout=2000)
                            if t and t.strip():
                                profile_name = t.strip()
                                break
                    except Exception:
                        continue

                try:
                    img = page.locator("img.pv-top-card-profile-picture__image--show").first
                    if img.is_visible(timeout=2000):
                        pic_url = img.get_attribute("src")
                except Exception:
                    pass
            except Exception:
                pass

            browser.close()
            return {"success": True, "profile_name": profile_name, "profile_url": profile_url, "profile_picture_url": pic_url}

    except Exception as e:
        err = str(e).split("\n")[0] if str(e).strip() else "Chromium failed to launch — run: venv\\Scripts\\playwright install chromium"
        log.error("test_connection failed", error=err)
        return {"success": False, "error": err}


def _sync_view_profile(linkedin_url, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright
    proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password) if proxy_host and proxy_port else None
    linkedin_url = _normalize_url(linkedin_url)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy=proxy, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=USER_AGENT)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/"}])
            page = ctx.new_page()
            page.goto(linkedin_url, timeout=30000, wait_until="commit")
            _rand_sleep(3, 6)
            browser.close()
            return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e).split("\n")[0]}


def _sync_send_connection(linkedin_url, note, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright
    proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password) if proxy_host and proxy_port else None
    linkedin_url = _normalize_url(linkedin_url)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy=proxy, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=USER_AGENT)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/"}])
            page = ctx.new_page()
            page.goto(linkedin_url, timeout=30000, wait_until="commit")
            _rand_sleep(2, 4)

            connected = False
            try:
                btn = page.locator('button:has-text("Connect")').first
                if btn.is_visible(timeout=4000):
                    btn.click()
                    connected = True
            except Exception:
                pass

            if not connected:
                try:
                    page.locator('button[aria-label*="More actions"]').first.click()
                    _rand_sleep(0.5, 1)
                    page.locator('span:has-text("Connect")').first.click()
                    connected = True
                except Exception:
                    pass

            if not connected:
                browser.close()
                return {"success": False, "error": "Connect button not found — may already be connected or profile is restricted"}

            _rand_sleep(1, 2)

            if note:
                try:
                    add_note = page.locator('button:has-text("Add a note")').first
                    if add_note.is_visible(timeout=3000):
                        add_note.click()
                        _rand_sleep(0.5, 1)
                        page.locator('textarea[name="message"]').fill(note[:299])
                        _rand_sleep(0.5, 1)
                except Exception:
                    pass

            try:
                send = page.locator('button:has-text("Send")').first
                if send.is_visible(timeout=3000):
                    send.click()
                else:
                    page.locator('button:has-text("Done")').first.click()
            except Exception as e:
                browser.close()
                return {"success": False, "error": str(e).split("\n")[0]}

            _rand_sleep(1, 2)
            browser.close()
            return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e).split("\n")[0]}


def _sync_send_message(linkedin_url, message, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright
    proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password) if proxy_host and proxy_port else None
    linkedin_url = _normalize_url(linkedin_url)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy=proxy, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=USER_AGENT)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/"}])
            page = ctx.new_page()
            page.goto(linkedin_url, timeout=30000, wait_until="commit")
            _rand_sleep(2, 3.5)

            try:
                page.locator('button:has-text("Message")').first.click(timeout=5000)
                _rand_sleep(1.5, 2.5)
            except Exception as e:
                browser.close()
                return {"success": False, "error": f"No message button: {str(e).split(chr(10))[0]}"}

            try:
                editor = page.locator('div[contenteditable="true"][role="textbox"]').first
                editor.click()
                _rand_sleep(0.3, 0.7)
                editor.type(message, delay=random.randint(30, 80))
                _rand_sleep(0.5, 1)
            except Exception as e:
                browser.close()
                return {"success": False, "error": f"Type failed: {str(e).split(chr(10))[0]}"}

            try:
                page.locator('button[type="submit"]:has-text("Send")').first.click(timeout=3000)
                _rand_sleep(1, 2)
            except Exception as e:
                browser.close()
                return {"success": False, "error": f"Send failed: {str(e).split(chr(10))[0]}"}

            browser.close()
            return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e).split("\n")[0]}


def _sync_check_accepted(linkedin_url, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright
    proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password) if proxy_host and proxy_port else None
    linkedin_url = _normalize_url(linkedin_url)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy=proxy, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=USER_AGENT)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/"}])
            page = ctx.new_page()
            page.goto(linkedin_url, timeout=30000, wait_until="commit")
            _rand_sleep(1.5, 2.5)

            try:
                if page.locator('button:has-text("Message")').first.is_visible(timeout=4000):
                    browser.close()
                    return {"accepted": True}
            except Exception:
                pass

            try:
                if page.locator('button:has-text("Pending")').first.is_visible(timeout=2000):
                    browser.close()
                    return {"accepted": False, "pending": True}
            except Exception:
                pass

            browser.close()
            return {"accepted": False, "pending": False}
    except Exception as e:
        return {"accepted": False, "error": str(e).split("\n")[0]}


# ── Async wrappers (called from FastAPI / campaign runner) ────────────

async def test_connection(li_at_cookie, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_test_connection, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)

async def view_profile(linkedin_url, li_at_cookie, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_view_profile, linkedin_url, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)

async def send_connection_request(linkedin_url, note=None, li_at_cookie=None, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_send_connection, linkedin_url, note, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)

async def send_message(linkedin_url, message, li_at_cookie=None, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_send_message, linkedin_url, message, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)

async def check_connection_accepted(linkedin_url, li_at_cookie, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_check_accepted, linkedin_url, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)

async def get_new_messages(li_at_cookie, proxy_host=None, proxy_port=None, proxy_username=None, proxy_password=None):
    return await asyncio.to_thread(_sync_get_messages, li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password)


def _sync_get_messages(li_at_cookie, proxy_host, proxy_port, proxy_username, proxy_password):
    from playwright.sync_api import sync_playwright
    proxy = _proxy_dict(proxy_host, proxy_port, proxy_username, proxy_password) if proxy_host and proxy_port else None
    messages = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy=proxy, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=USER_AGENT)
            ctx.add_cookies([{"name": "li_at", "value": li_at_cookie, "domain": ".linkedin.com", "path": "/"}])
            page = ctx.new_page()
            page.goto("https://www.linkedin.com/messaging/", timeout=30000, wait_until="commit")
            _rand_sleep(2, 3)

            for convo in page.locator(".msg-conversation-listitem").all()[:10]:
                try:
                    name = convo.locator(".msg-conversation-listitem__participant-names span").first.text_content(timeout=2000)
                    snippet = convo.locator(".msg-conversation-card__message-snippet-body").first.text_content(timeout=2000)
                    href = convo.locator("a").first.get_attribute("href")
                    messages.append({"sender_name": (name or "").strip(), "snippet": (snippet or "").strip(), "profile_url": f"https://www.linkedin.com{href}" if href else None})
                except Exception:
                    continue

            browser.close()
    except Exception as e:
        log.error("get_new_messages failed", error=str(e).split("\n")[0])
    return messages
