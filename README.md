# Reachforge

LinkedIn outreach automation at scale.

## Quick Start

**Prerequisites:** Docker + Docker Compose

```bash
# 1. Clone and configure
cp .env.example .env
# Edit .env — set OPENAI_API_KEY, ENCRYPTION_KEY, and change all passwords

# 2. Start everything
docker compose up --build

# 3. Open the app
open http://localhost:3000
```

## Architecture

| Service | Port | Purpose |
|---------|------|---------|
| Frontend (Next.js) | 3000 | Web UI |
| Backend (FastAPI) | 8000 | REST API + WebSocket |
| Worker (Celery) | — | Background automation |
| Beat (Celery Beat) | — | Scheduler |
| PostgreSQL | 5432 | Primary database |
| Redis | 6379 | Task queue + cache |
| Qdrant | 6333 | Vector embeddings |
| MinIO | 9000/9001 | File storage |
| Nginx | 80 | Reverse proxy |

## Generating the ENCRYPTION_KEY

```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

## Build Order

1. Docker + DB setup ✅
2. Account Manager ✅
3. Brand DNA Builder ✅
4. Campaign Builder ✅
5. ICP Finder worker ✅
6. Connection Sender + Acceptance Checker ✅
7. DM Sender with AI personalization ✅
8. Reply Checker with auto-reply ✅
9. Unified Inbox with WebSockets ✅
10. Unipile omnichannel ✅
11. Analytics dashboard ✅
12. Hardening (retries, alerting) — next phase

## Environment Variables

See `.env.example` for all required variables.

Key variables:
- `OPENAI_API_KEY` — GPT-4o for qualification and message generation
- `ENCRYPTION_KEY` — Fernet key for encrypting LinkedIn passwords
- `UNIPILE_API_KEY` — For email/WhatsApp omnichannel
- `POSTGRES_PASSWORD`, `REDIS_PASSWORD` — change from defaults

## Safety Notes

- Default connection limit: 20/day per account (configurable, max 50 recommended)
- Workers run with randomized delays between actions
- Sessions persist via cookies — no repeated logins
- Each account uses its own assigned proxy IP
