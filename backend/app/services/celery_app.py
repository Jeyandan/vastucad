"""Celery + Redis background task setup with synchronous fallback when Redis is offline."""

from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "vastucad",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]


def is_redis_available() -> bool:
    try:
        import redis
        r = redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        r.ping()
        return True
    except Exception:
        return False
