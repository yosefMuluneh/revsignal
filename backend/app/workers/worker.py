import logging

from rq import Worker

from app.core.config import get_settings
from app.workers.queue import QUEUE_NAME, get_redis_connection


def main() -> None:
    logging.basicConfig(level=get_settings().log_level)
    connection = get_redis_connection()
    try:
        # RQ's scheduler is required to promote jobs delayed by Retry(interval=...).
        Worker([QUEUE_NAME], connection=connection).work(with_scheduler=True)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
