import httpx
from app.config import settings
import structlog

log = structlog.get_logger()


class UnipileClient:
    def __init__(self):
        self.base_url = settings.unipile_base_url.rstrip("/")
        self.api_key = settings.unipile_api_key
        self.headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

    async def create_hosted_auth_link(
        self,
        account_type: str,  # "email" or "whatsapp"
        name: str,
        success_redirect_url: str,
        failure_redirect_url: str,
    ) -> str:
        """Create a Unipile hosted auth link. Returns the URL the user must visit."""
        if account_type == "email":
            payload = {
                "type": "EMAIL",
                "name": name,
                "success_redirect_url": success_redirect_url,
                "failure_redirect_url": failure_redirect_url,
                "api_url": self.base_url,
            }
        else:
            payload = {
                "type": "MESSAGING",
                "name": name,
                "providers_filter": ["WHATSAPP"],
                "success_redirect_url": success_redirect_url,
                "failure_redirect_url": failure_redirect_url,
                "api_url": self.base_url,
            }

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.base_url}/hosted/accounts/link",
                headers=self.headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("url", "")

    async def send_email(self, account_id: str, to_email: str, subject: str, body: str):
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.base_url}/emails",
                headers=self.headers,
                json={
                    "account_id": account_id,
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "body": body,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def send_whatsapp(self, account_id: str, to_phone: str, message: str):
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.base_url}/chats/messages",
                headers=self.headers,
                json={
                    "account_id": account_id,
                    "attendees_ids": [to_phone],
                    "text": message,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def enrich_email(self, first_name: str, last_name: str, company: str) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    "https://api.apollo.io/v1/people/match",
                    json={
                        "first_name": first_name,
                        "last_name": last_name,
                        "organization_name": company,
                    },
                    headers={"Content-Type": "application/json"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    person = data.get("person", {})
                    return person.get("email")
        except Exception as e:
            log.warning("Email enrichment failed", error=str(e))
        return None

    async def list_accounts(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{self.base_url}/accounts", headers=self.headers)
            resp.raise_for_status()
            return resp.json().get("items", [])
