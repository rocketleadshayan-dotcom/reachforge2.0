"""
One-off test: send connection requests directly to campaign leads.
No proxy — uses the li_at cookie on direct connection (works since cookie was created without proxy).
Run: venv\Scripts\python test_send_connections.py
"""
import asyncio
import sys
sys.path.insert(0, ".")
asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())


async def run():
    from database import engine, Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from database import AsyncSessionLocal
    from sqlalchemy import text

    async with AsyncSessionLocal() as db:
        # Get the active campaign
        r = await db.execute(text("SELECT id, name, account_id FROM campaigns WHERE status='active' LIMIT 1"))
        camp = r.fetchone()
        if not camp:
            print("No active campaign found.")
            return
        print(f"Campaign: {camp[1]} (id={camp[0]})")

        # Get the account (NO proxy — use direct connection)
        acc = await db.execute(text("SELECT id, label, li_at_cookie, status FROM linkedin_accounts WHERE id=:id"), {"id": camp[2]})
        account = acc.fetchone()
        if not account:
            print("No account linked to campaign.")
            return
        if account[3] != "connected":
            print(f"Account status is '{account[3]}' — must be 'connected' to send. Aborting.")
            return
        print(f"Account: {account[1]} (status={account[3]})")
        print("Proxy: DISABLED for this test (direct connection — cookie IP)\n")

        # Get campaign leads
        r2 = await db.execute(text(
            "SELECT cl.id, cl.lead_id, l.linkedin_url, l.first_name, l.last_name "
            "FROM campaign_leads cl JOIN leads l ON l.id=cl.lead_id "
            "WHERE cl.campaign_id=:cid",
            ), {"cid": camp[0]})
        leads = r2.fetchall()
        print(f"Found {len(leads)} leads in campaign.\n")

    # Send connection requests one by one — NO proxy
    from services.linkedin_browser import send_connection_request

    results = []
    for i, (cl_id, lead_id, url, fname, lname) in enumerate(leads):
        name = f"{fname or ''} {lname or ''}".strip() or url
        print(f"[{i+1}/{len(leads)}] Sending to {name} ({url})")
        result = await send_connection_request(
            linkedin_url=url,
            note=None,          # No note for clean test
            li_at_cookie=account[2],
            proxy_host=None,    # NO proxy
            proxy_port=None,
        )
        status = "[OK] sent" if result["success"] else f"[FAIL] {result.get('error', '')[:80]}"
        print(f"         {status}\n")
        results.append({"lead": name, "url": url, "result": result})

        # Small pause between requests (human-like)
        if i < len(leads) - 1:
            import time; time.sleep(8)

    # Summary
    sent = sum(1 for r in results if r["result"]["success"])
    failed = len(results) - sent
    print(f"\n=== DONE: {sent} sent, {failed} failed ===")
    for r in results:
        icon = "[OK]" if r["result"]["success"] else "[FAIL]"
        err = f" — {r['result'].get('error', '')[:60]}" if not r["result"]["success"] else ""
        print(f"  {icon} {r['lead']}{err}")


asyncio.run(run())
