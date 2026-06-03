from celery import Celery
from celery.schedules import crontab
from app.config import settings

celery_app = Celery(
    "reachforge",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.workers.account_runner",      # main daily runner — one browser per account
        "app.workers.connection_sender",   # kept for reset_daily_counters task
        "app.workers.connection_cleanup",  # weekly stale-request cleanup
        "app.workers.session_keepalive",   # Mon/Thu session refresh
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
)

celery_app.conf.beat_schedule = {
    # ── Main daily runner — opens ONE browser per account, does everything ──
    "account-runner-daily": {
        "task": "app.workers.account_runner.run_all_accounts",
        "schedule": crontab(hour="9", minute="30"),   # 9:30am UTC
    },

    # ── Midnight counter reset ───────────────────────────────────────────────
    "reset-daily-counters": {
        "task": "app.workers.connection_sender.reset_daily_counters",
        "schedule": crontab(hour="0", minute="1"),
    },

    # ── Weekly cleanup of stale pending connections ──────────────────────────
    "connection-cleanup-weekly": {
        "task": "app.workers.connection_cleanup.run_connection_cleanup",
        "schedule": crontab(hour="2", minute="0", day_of_week="0"),  # Sunday 2am
    },

    # ── Session keepalive — touches LinkedIn to keep profile fresh ───────────
    "session-keepalive": {
        "task": "app.workers.session_keepalive.run_session_keepalive",
        "schedule": crontab(hour="7", minute="0", day_of_week="1,4"),  # Mon + Thu 7am
    },
}
