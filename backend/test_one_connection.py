"""
Test sending a connection request to a specific LinkedIn URL you provide.
Usage: venv\Scripts\python test_one_connection.py https://linkedin.com/in/someone
"""
import sys, sqlite3, time
from pathlib import Path

if len(sys.argv) < 2:
    print("Usage: venv\\Scripts\\python test_one_connection.py https://linkedin.com/in/username")
    sys.exit(1)

TARGET_URL = sys.argv[1].strip()
if not TARGET_URL.startswith("http"):
    TARGET_URL = "https://www.linkedin.com/in/" + TARGET_URL.lstrip("/")

DB_PATH = str(Path(__file__).parent / "reachforge.db")
con = sqlite3.connect(DB_PATH)
row = con.execute("SELECT li_at_cookie, label FROM linkedin_accounts WHERE status='connected' LIMIT 1").fetchone()
con.close()

if not row:
    print("No connected account — add and verify an account first")
    sys.exit(1)

cookie, acct_label = row
print(f"Account : {acct_label}")
print(f"Target  : {TARGET_URL}")
print(f"Proxy   : none (direct connection)")
print()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=False,  # Visible so you can watch
        args=["--no-sandbox"],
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

    print("Navigating to profile...")
    page.goto(TARGET_URL, timeout=30000, wait_until="commit")
    time.sleep(5)

    print(f"URL: {page.url}")

    # Try direct Connect button
    connected = False
    try:
        btn = page.locator('button:has-text("Connect")').first
        if btn.is_visible(timeout=3000):
            print("Found 'Connect' button — clicking...")
            btn.click()
            connected = True
    except Exception:
        pass

    # Try More → Connect dropdown
    if not connected:
        try:
            more = page.locator('button[aria-label*="More actions"]').first
            if more.is_visible(timeout=2000):
                print("No direct Connect — trying 'More actions' dropdown...")
                more.click()
                time.sleep(1)
                conn_opt = page.locator('span:has-text("Connect"), div[aria-label*="Connect"]').first
                if conn_opt.is_visible(timeout=2000):
                    conn_opt.click()
                    connected = True
                    print("Found Connect in dropdown — clicked")
        except Exception:
            pass

    if not connected:
        # Show what buttons ARE visible
        visible = []
        for b in page.locator("button").all():
            try:
                t = b.text_content(timeout=300)
                if t and t.strip() and b.is_visible(timeout=200):
                    visible.append(t.strip())
            except Exception:
                pass
        print(f"\nNo Connect option found. Visible buttons: {visible}")
        print("This profile may be in 'Follow' mode — try a different LinkedIn profile URL.")
        time.sleep(5)
        browser.close()
        sys.exit(0)

    time.sleep(2)

    # Handle the modal (add note or send directly)
    try:
        send_btn = page.locator('button:has-text("Send without a note"), button:has-text("Send")').first
        if send_btn.is_visible(timeout=3000):
            print("Clicking Send...")
            send_btn.click()
            time.sleep(2)
            print("\nSUCCESS — connection request sent!")
        else:
            done = page.locator('button:has-text("Done")').first
            done.click()
            print("\nSUCCESS — connection request sent!")
    except Exception as e:
        print(f"\nCouldn't confirm send: {e}")

    time.sleep(5)
    browser.close()
