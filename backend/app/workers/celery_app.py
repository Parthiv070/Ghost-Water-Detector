from celery import Celery
from celery.schedules import crontab
from ..config import settings

celery = Celery(
    "ghostwater",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_rate_limit="50/s",
    broker_connection_retry_on_startup=True,
)

celery.conf.beat_schedule = {
    "check-stale-work-orders": {
        "task": "app.workers.tasks.check_stale_work_orders",
        "schedule": crontab(minute="*/30"),
    },
}
