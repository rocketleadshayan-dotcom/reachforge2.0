import asyncio
import sys
sys.path.insert(0, '.')

asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

async def run():
    from database import engine, Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from database import AsyncSessionLocal
    from sqlalchemy import text

    async with AsyncSessionLocal() as db:
        # Fix all leads with missing https://
        r = await db.execute(text("SELECT id, linkedin_url FROM leads"))
        leads = r.fetchall()
        fixed = 0
        for lid, url in leads:
            new_url = url.strip()
            if not new_url.startswith("http"):
                if "linkedin.com" in new_url:
                    new_url = "https://www." + new_url.lstrip("www.")
                else:
                    new_url = "https://" + new_url
                await db.execute(
                    text("UPDATE leads SET linkedin_url = :url WHERE id = :id"),
                    {"url": new_url, "id": lid}
                )
                print(f"Fixed: {url}  ->  {new_url}")
                fixed += 1

        # Reset in_progress leads to pending so they retry from the start
        r2 = await db.execute(text(
            "UPDATE campaign_leads SET status='pending', current_node_id=NULL, "
            "next_action_at=NULL, error_message=NULL WHERE status='in_progress'"
        ))
        print(f"Reset {r2.rowcount} leads back to pending (will retry on next scheduler run)")

        # Clear the failed activity logs
        await db.execute(text("DELETE FROM activities WHERE status='failed' AND type='profile_view'"))
        print("Cleared failed activity logs")

        await db.commit()
        print(f"\nDone — fixed {fixed} URLs. Scheduler runs every 5 min and will retry automatically.")

asyncio.run(run())
