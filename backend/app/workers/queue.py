from redis import Redis
from rq import Queue, Retry

from app.core.config import get_settings

QUEUE_NAME = "research"


def get_redis_connection() -> Redis:
    return Redis.from_url(get_settings().redis_url, socket_connect_timeout=3, socket_timeout=5)


def get_research_queue(connection: Redis | None = None) -> Queue:
    return Queue(
        QUEUE_NAME,
        connection=connection or get_redis_connection(),
        default_timeout=get_settings().research_job_timeout_seconds,
    )


def research_retry_policy() -> Retry:
    return Retry(max=2, interval=[30, 120])
