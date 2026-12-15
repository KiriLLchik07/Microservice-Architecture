"""Redis holds only ready letter IDs. PostgreSQL owns delivery state and retries."""

import os
from functools import lru_cache

from redis import Redis
from sqlalchemy import select

from shared.utils import now

from .database import db
from .letters import Letter

READY = "mail:ready"


@lru_cache(maxsize=1)
def client() -> Redis:
    """Возвращает клиент Redis для текущего процесса."""
    return Redis.from_url(
        os.environ["REDIS_URL"],
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=5,
    )


def enqueue_due() -> None:
    # Rebuild the first page every tick. NX bounds the queue even when the
    # consumer is down. A crash after pop cannot lose a committed letter.
    """Добавляет в Redis идентификаторы писем, для которых наступил срок отправки."""
    with db() as session:
        due = session.execute(
            select(Letter.id, Letter.due)
            .where(Letter.sent.is_(False), Letter.due <= now())
            .order_by(Letter.due, Letter.id)
            .limit(100)
        )
        jobs = {key: when.timestamp() for key, when in due}
    if jobs:
        client().zadd(READY, jobs, nx=True)


def pull() -> str | None:
    """Забирает из Redis одно задание или возвращает None по истечении времени ожидания."""
    result = client().bzpopmin(READY, timeout=2)
    if not result:
        return None
    if not isinstance(result, (tuple, list)) or not isinstance(result[1], str):
        raise ValueError("Некорректный ответ Redis")
    return result[1]
