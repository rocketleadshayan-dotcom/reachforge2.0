from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db
from models.account import LinkedInAccount
import services.linkedin_browser as browser

router = APIRouter()


class AccountCreate(BaseModel):
    label: str
    li_at_cookie: str
    proxy_host: Optional[str] = None
    proxy_port: Optional[int] = None
    proxy_username: Optional[str] = None
    proxy_password: Optional[str] = None
    daily_connection_limit: int = 20
    daily_message_limit: int = 50


class AccountUpdate(BaseModel):
    label: Optional[str] = None
    li_at_cookie: Optional[str] = None
    proxy_host: Optional[str] = None
    proxy_port: Optional[int] = None
    proxy_username: Optional[str] = None
    proxy_password: Optional[str] = None
    daily_connection_limit: Optional[int] = None
    daily_message_limit: Optional[int] = None
    is_active: Optional[bool] = None


class AccountOut(BaseModel):
    id: str
    label: str
    proxy_host: Optional[str]
    proxy_port: Optional[int]
    proxy_username: Optional[str]
    profile_name: Optional[str]
    profile_url: Optional[str]
    profile_picture_url: Optional[str]
    status: str
    error_message: Optional[str]
    daily_connection_limit: int
    daily_message_limit: int
    connections_sent_today: int
    messages_sent_today: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


async def _test_and_update(account_id: str):
    from database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        account = await db.get(LinkedInAccount, account_id)
        if not account:
            return

        result = await browser.test_connection(
            li_at_cookie=account.li_at_cookie,
            proxy_host=account.proxy_host,
            proxy_port=account.proxy_port,
            proxy_username=account.proxy_username,
            proxy_password=account.proxy_password,
        )

        if result["success"]:
            account.status = "connected"
            account.profile_name = result.get("profile_name")
            account.profile_url = result.get("profile_url")
            account.profile_picture_url = result.get("profile_picture_url")
            # Show a warning if proxy IP didn't match but cookie is valid
            if result.get("_warning") == "proxy_ip_mismatch":
                account.error_message = (
                    "⚠️ Connected (cookie valid) but proxy IP differs from cookie origin. "
                    "For full safety: get li_at while browsing through this proxy."
                )
            else:
                account.error_message = None
        else:
            account.status = "error"
            account.error_message = result.get("error", "Connection failed")

        account.updated_at = datetime.utcnow()
        await db.commit()


@router.get("/", response_model=list[AccountOut])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(LinkedInAccount).order_by(LinkedInAccount.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=AccountOut)
async def create_account(
    data: AccountCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    account = LinkedInAccount(**data.model_dump())
    db.add(account)
    await db.commit()
    await db.refresh(account)
    background_tasks.add_task(_test_and_update, account.id)
    return account


@router.get("/{account_id}", response_model=AccountOut)
async def get_account(account_id: str, db: AsyncSession = Depends(get_db)):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(404, "Account not found")
    return account


@router.patch("/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: str,
    data: AccountUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(404, "Account not found")

    for k, v in data.model_dump(exclude_none=True).items():
        setattr(account, k, v)

    account.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(account)

    # Re-test connection if cookie was updated
    if data.li_at_cookie:
        background_tasks.add_task(_test_and_update, account.id)

    return account


@router.post("/{account_id}/test", response_model=AccountOut)
async def test_account(
    account_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(404, "Account not found")

    account.status = "pending"
    await db.commit()
    await db.refresh(account)

    background_tasks.add_task(_test_and_update, account.id)
    return account


@router.delete("/{account_id}", status_code=204)
async def delete_account(account_id: str, db: AsyncSession = Depends(get_db)):
    account = await db.get(LinkedInAccount, account_id)
    if not account:
        raise HTTPException(404, "Account not found")
    await db.delete(account)
    await db.commit()
