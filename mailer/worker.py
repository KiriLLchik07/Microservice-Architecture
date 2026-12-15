"""Получает задания из Redis, передаёт их на доставку."""

import logging
import time

from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from platform_storage import mail_queue

from .delivery import deliver


def run() -> None:
    """Ожидает задания из Redis и возобновляет обработку после сбоя соединения."""
    while True:
        try:
            key = mail_queue.pull()
            if key is not None:
                deliver(key)
        except (RedisError, SQLAlchemyError):
            logging.exception("Не удалось получить или обработать задание")
            time.sleep(2)


if __name__ == "__main__":
    run()
