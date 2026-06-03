"""Debug: load one LinkedIn profile and show all visible buttons."""
import sys, time, sqlite3
from pathlib import Path

DB_PATH = str(Path(__file__).parent / "reachforge.db")
TEST_URL = "https://www.linkedin.com/in/hafiznoor115"

# Get cookie directly from SQLite (sync, no asyncio needed)
con = sqlite3.connect(DB_PATH)
row = con.execute("SELECT li_at_cookie, label FROM linkedin_accounts WHERE status='connected' LIMIT 1").fetchone()
con.close()

if not row:
    print("No connected account found")
    sys.exit(1)

cookie, label = row
print(f"Account: {label}")
print(f"Profile:  {TEST_URL}")
print("Browser opening — watch the screen...\n")

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=False,
        args=["--no-sandbox", "--start-maximized"],
    )
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 800},
    )
    ctx.add_cookies([{
        "name": "li_at", "value": cookie,
        "domain": ".linkedin.com", "path": "/",
        "httpOnly": True, "secure": True,
    }])
    page = ctx.new_page()

    page.goto(TEST_URL, timeout=30000, wait_until="commit")
    time.sleep(5)

    print(f"Landed on: {page.url}")
    print(f"Title: {page.title()}\n")

    # Show all visible buttons
    buttons = page.locator("button").all()
    print(f"Buttons found ({len(buttons)} total):")
    seen = set()
    for btn in buttons:
        try:
            txt = btn.text_content(timeout=500) or ""
            txt = txt.strip()
            vis = btn.is_visible(timeout=300)
            if txt and vis and txt not in seen:
                seen.add(txt)
                print(f"  [VISIBLE] {txt[:70]!r}")
        except Exception:
            pass

    print("\nChecking key buttons:")
    for label in ["Connect", "Follow", "Message", "Pending", "More actions"]:
        try:
            el = page.locator(f'button:has-text("{label}")').first
            vis = el.is_visible(timeout=1000)
            print(f"  {label!r}: {'VISIBLE' if vis else 'not visible'}")
        except Exception as e:
            print(f"  {label!r}: error - {e}")

    print("\nClosing in 8 seconds...")
    time.sleep(8)
    browser.close()
