import asyncio
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

# Windows asyncio fix for Playwright
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from database import engine, Base
from api import accounts, brand_dna, campaigns, leads, inbox, analytics

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    log.info("Database ready")

    # Create uploads directory
    from pathlib import Path
    from config import settings
    Path(settings.uploads_dir).mkdir(exist_ok=True)

    # Start campaign scheduler
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from services.campaign_runner import run_campaigns

    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_campaigns, "interval", minutes=5, id="campaign_runner")
    scheduler.start()
    log.info("Campaign scheduler started — runs every 5 minutes")

    yield

    scheduler.shutdown()
    await engine.dispose()


app = FastAPI(title="Reachforge API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(accounts.router, prefix="/accounts", tags=["accounts"])
app.include_router(brand_dna.router, prefix="/brand-dna", tags=["brand-dna"])
app.include_router(campaigns.router, prefix="/campaigns", tags=["campaigns"])
app.include_router(leads.router, prefix="/leads", tags=["leads"])
app.include_router(inbox.router, prefix="/inbox", tags=["inbox"])
app.include_router(analytics.router, prefix="/analytics", tags=["analytics"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}
