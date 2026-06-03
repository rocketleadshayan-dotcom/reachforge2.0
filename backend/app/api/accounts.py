import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, field_validator
from typing import Optional
from app.database import get_db
from app.models.account import LinkedInAccount
from app.security import encrypt, decrypt
import structlog

log = structlog.get_logger()
router = APIRouter()


class AccountCreate(BaseModel):
    name: str
    email: str
    password: str
    # Proxy is required — LinkedIn must always be accessed from one fixed IP
    proxy_host: str
    proxy_port: int
    proxy_username: Optional[str] = None
    proxy_password: Optional[str] = None
    daily_connection_limit: int = 20
    daily_dm_limit: int = 30

    @field_validator("proxy_host")
    @classmethod
    def proxy_required(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Proxy host is required. Each account must use a dedicated proxy IP.")
        return v.strip()

    @field_validator("proxy_port")
    @classmethod
    def port_valid(cls, v: int) -> int:
        if v <= 0 or v > 65535:
            raise ValueError("Invalid proxy port")
        return v


class AccountUpdate(BaseModel):
    name: Optional[str] = None
    password: Optional[str] = None
    daily_connection_limit: Optional[int] = None
    daily_dm_limit: Optional[int] = None
    proxy_host: Optional[str] = None
    proxy_port: Optional[int] = None
    proxy_username: Optional[str] = None
    proxy_password: Optional[str] = None
    status: Optional[str] = None


class AccountOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    proxy_host: str
    proxy_port: int
    daily_connection_limit: int
    daily_dm_limit: int
    connections_sent_today: int
    dms_sent_today: int
    status: str
    last_error: Optional[str]

    class Config:
        from_attributes = True


class ConnectResponse(BaseModel):
    account: AccountOut
    success: bool
    message: str


@router.post("/", response_model=ConnectResponse, status_code=status.HTTP_201_CREATED)
async def create_account(data: AccountCreate, db: AsyncSession = Depends(get_db)):
    """
    Create account AND immediately establish LinkedIn session through the proxy.
    LinkedIn will only ever see traffic from this proxy IP.
    """
    existing = await db.execute(select(LinkedInAccount).where(LinkedInAccount.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Account with this email already exists")

    account = LinkedInAccount(
        name=data.name,
        email=data.email,
        password_encrypted=encrypt(data.password),
        proxy_host=data.proxy_host,
        proxy_port=data.proxy_port,
        proxy_username=data.proxy_username,
        proxy_password_encrypted=encrypt(data.proxy_password) if data.proxy_password else None,
        daily_connection_limit=data.daily_connection_limit,
        daily_dm_limit=data.daily_dm_limit,
        status="connecting",
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)

    # Establish the LinkedIn session through the proxy right now
    success, message = await _establish_session(account)

    account.status = "active" if success else "error"
    account.last_error = None if success else message
    await db.commit()
    await db.refresh(account)

    return ConnectResponse(account=account, success=success, message=message)


@router.post("/{account_id}/reconnect", response_model=ConnectResponse)
async def reconnect_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Re-establish the LinkedIn session through the proxy (e.g. after session expiry)."""
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Delete stale session file so it re-logs in fresh
    from pathlib import Path
    session_file = Path("sessions") / f"{account.id}.json"
    session_file.unlink(missing_ok=True)

    success, message = await _establish_session(account)
    account.status = "active" if success else "error"
    account.last_error = None if success else message
    await db.commit()
    await db.refresh(account)

    return ConnectResponse(account=account, success=success, message=message)


async def _establish_session(account: LinkedInAccount) -> tuple[bool, str]:
    """Log into LinkedIn through the account's proxy and save the session."""
    from app.linkedin.browser import LinkedInBrowser

    try:
        async with LinkedInBrowser(account) as browser:
            page = await browser.new_page()

            # Navigate to feed — if session file exists and is valid this returns True immediately
            await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
            import asyncio, random
            await asyncio.sleep(random.uniform(2, 4))

            if await browser.check_for_detection(page):
                return False, "LinkedIn showed a security check. Complete it manually on LinkedIn.com using your proxy, then click Reconnect."

            if browser._is_on_feed(page.url):
                return True, f"Connected successfully via proxy {account.proxy_host}"

            # Need to log in
            await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(1, 2))

            password = decrypt(account.password_encrypted)

            await page.click("#username")
            await asyncio.sleep(random.uniform(0.3, 0.7))
            for char in account.email:
                await page.keyboard.type(char, delay=random.randint(50, 150))
            await asyncio.sleep(random.uniform(0.5, 1.0))

            await page.click("#password")
            await asyncio.sleep(random.uniform(0.3, 0.6))
            for char in password:
                await page.keyboard.type(char, delay=random.randint(50, 150))
            await asyncio.sleep(random.uniform(0.5, 1.2))

            await page.click("button[type=submit]")
            await page.wait_for_load_state("domcontentloaded", timeout=15000)
            await asyncio.sleep(random.uniform(3, 5))

            final_url = page.url
            log.info("Post-login URL", url=final_url, email=account.email, proxy=account.proxy_host)

            if await browser.check_for_detection(page):
                return False, "LinkedIn triggered a security check after login. Complete it manually on LinkedIn.com, then click Reconnect."

            if "linkedin.com" in final_url and "login" not in final_url and "authwall" not in final_url:
                return True, f"Connected successfully via proxy {account.proxy_host}"

            if "login" in final_url:
                return False, "Wrong email or password — login was rejected by LinkedIn."

            return False, f"Login did not complete. Ended up at: {final_url[:80]}"

    except Exception as e:
        err = str(e).replace("\n", " ")[:200]
        log.error("Session establishment error", email=account.email, error=err)
        return False, f"Connection error: {err}"


@router.get("/", response_model=list[AccountOut])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(LinkedInAccount).order_by(LinkedInAccount.created_at.desc()))
    return result.scalars().all()


@router.get("/{account_id}", response_model=AccountOut)
async def get_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.patch("/{account_id}", response_model=AccountOut)
async def update_account(account_id: uuid.UUID, data: AccountUpdate, db: AsyncSession = Depends(get_db)):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    updates = data.model_dump(exclude_none=True)
    if "password" in updates:
        account.password_encrypted = encrypt(updates.pop("password"))
    if "proxy_password" in updates:
        account.proxy_password_encrypted = encrypt(updates.pop("proxy_password"))
    for k, v in updates.items():
        setattr(account, k, v)

    await db.commit()
    await db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Delete all related records first to avoid FK constraint failures
    from sqlalchemy import text
    aid = str(account_id)
    await db.execute(text("DELETE FROM outreach_events WHERE prospect_id IN (SELECT id FROM prospects WHERE account_id = :aid)"), {"aid": aid})
    await db.execute(text("DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE prospect_id IN (SELECT id FROM prospects WHERE account_id = :aid))"), {"aid": aid})
    await db.execute(text("DELETE FROM conversations WHERE prospect_id IN (SELECT id FROM prospects WHERE account_id = :aid)"), {"aid": aid})
    await db.execute(text("DELETE FROM prospects WHERE account_id = :aid"), {"aid": aid})
    await db.execute(text("DELETE FROM campaign_accounts WHERE account_id = :aid"), {"aid": aid})
    await db.execute(text("DELETE FROM linkedin_accounts WHERE id = :aid"), {"aid": aid})
    await db.commit()

    # Remove persistent browser profile from disk
    import shutil
    from pathlib import Path
    profile = Path("profiles") / aid
    if profile.exists():
        shutil.rmtree(profile, ignore_errors=True)
