from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from app.database import engine, Base
from app.api import accounts, brand_dna, campaigns, prospects, inbox, analytics, unipile
from app.websocket import router as ws_router

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    log.info("Database tables created")

    # Add new columns that didn't exist in older schema versions (safe no-op if already present)
    try:
        from sqlalchemy import text as _text
        from app.database import AsyncSessionLocal as _ASL
        async with _ASL() as _db:
            await _db.execute(_text("ALTER TABLE brand_dna ADD COLUMN IF NOT EXISTS ai_insights TEXT"))
            await _db.commit()
    except Exception as _e:
        log.warning("Could not apply schema migration", error=str(_e))

    # Reset any Brand DNA stuck in "processing" — they were interrupted by a restart
    try:
        from sqlalchemy import text
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            await db.execute(text(
                "UPDATE brand_dna SET processing_status = 'error', "
                "processing_error = 'Processing was interrupted by a server restart. Please save again to retry.' "
                "WHERE processing_status = 'processing'"
            ))
            await db.commit()
    except Exception as e:
        log.warning("Could not reset stuck brand DNA", error=str(e))

    yield
    await engine.dispose()


app = FastAPI(
    title="Reachforge API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(accounts.router, prefix="/accounts", tags=["accounts"])
app.include_router(brand_dna.router, prefix="/brand-dna", tags=["brand-dna"])
app.include_router(campaigns.router, prefix="/campaigns", tags=["campaigns"])
app.include_router(prospects.router, prefix="/prospects", tags=["prospects"])
app.include_router(inbox.router, prefix="/inbox", tags=["inbox"])
app.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
app.include_router(unipile.router, prefix="/unipile", tags=["unipile"])
app.include_router(ws_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
