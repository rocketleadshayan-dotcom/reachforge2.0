import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.unipile_account import UnipileAccount
from app.integrations.unipile import UnipileClient

router = APIRouter()


class UnipileAccountCreate(BaseModel):
    name: str
    account_type: str  # email, whatsapp
    external_account_id: str
    provider: Optional[str] = None


class UnipileAccountOut(BaseModel):
    id: uuid.UUID
    name: str
    account_type: str
    external_account_id: str
    provider: Optional[str]
    status: str

    class Config:
        from_attributes = True


class HostedAuthRequest(BaseModel):
    account_type: str  # "email" or "whatsapp"
    name: str
    redirect_base: Optional[str] = "http://localhost:3000"


class HostedAuthResponse(BaseModel):
    url: str


@router.get("/accounts", response_model=list[UnipileAccountOut])
async def list_unipile_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UnipileAccount))
    return result.scalars().all()


@router.post("/accounts/hosted-auth", response_model=HostedAuthResponse)
async def get_hosted_auth_url(data: HostedAuthRequest):
    """Generate a Unipile hosted-auth URL so the user can connect their account."""
    client = UnipileClient()
    try:
        url = await client.create_hosted_auth_link(
            account_type=data.account_type,
            name=data.name,
            success_redirect_url=f"{data.redirect_base}/dashboard/settings?connected=true",
            failure_redirect_url=f"{data.redirect_base}/dashboard/settings?error=true",
        )
        if not url:
            raise HTTPException(status_code=502, detail="Unipile returned no URL")
        return {"url": url}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Unipile error: {str(e)}")


@router.post("/accounts/sync")
async def sync_unipile_accounts(db: AsyncSession = Depends(get_db)):
    """Pull all accounts from Unipile and upsert into the local DB."""
    client = UnipileClient()
    try:
        remote = await client.list_accounts()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Unipile error: {str(e)}")

    synced = 0
    for acct in remote:
        ext_id = acct.get("id") or acct.get("account_id", "")
        provider = acct.get("provider", "") or acct.get("type", "")
        account_type = "email" if "mail" in provider.lower() or acct.get("type") == "EMAIL" else "whatsapp"

        existing = await db.execute(
            select(UnipileAccount).where(UnipileAccount.external_account_id == ext_id)
        )
        row = existing.scalar_one_or_none()
        if row is None:
            db.add(UnipileAccount(
                name=acct.get("name", ext_id),
                account_type=account_type,
                external_account_id=ext_id,
                provider=provider,
                status=acct.get("status", "active"),
            ))
            synced += 1

    await db.commit()
    return {"synced": synced, "total": len(remote)}


@router.post("/accounts", response_model=UnipileAccountOut, status_code=201)
async def add_unipile_account(data: UnipileAccountCreate, db: AsyncSession = Depends(get_db)):
    account = UnipileAccount(
        name=data.name,
        account_type=data.account_type,
        external_account_id=data.external_account_id,
        provider=data.provider,
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


@router.delete("/accounts/{account_id}", status_code=204)
async def delete_unipile_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    acct = await db.get(UnipileAccount, account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Unipile account not found")
    await db.delete(acct)
    await db.commit()
