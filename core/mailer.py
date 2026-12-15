"""Standalone pull worker. Only this process connects to SMTP."""

import logging
import os
import smtplib
import time
from datetime import timedelta
from email.message import EmailMessage

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from common import now

from . import mail_queue
from .storage import Letter, db


def send(letter: Letter) -> None:
    """Формирует письмо со ссылкой на кабинет и отправляет его через SMTP."""
    msg = EmailMessage()
    msg["From"] = "talks@conference.test"
    msg["To"] = letter.recipient + "@conference.test"
    msg["Subject"] = letter.subject
    msg["Message-ID"] = f"<{letter.id}@conference.test>"
    msg.set_content(f"{letter.subject}. Подробности в кабинете {os.environ['WEB_URL']}")
    with smtplib.SMTP(
        os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "1025")), timeout=2
    ) as smtp:
        smtp.send_message(msg)


def deliver(key: str) -> None:
    """Отправляет готовое письмо по идентификатору и назначает время следующей попытки при сбое."""
    with db.begin() as s:
        letter = s.scalar(
            select(Letter)
            .where(Letter.id == key, Letter.sent.is_(False), Letter.due <= now())
            .with_for_update(skip_locked=True)
        )
        if not letter:
            return
        letter.attempts += 1
        try:
            send(letter)
            letter.sent = True
            letter.error = None
        except OSError as exc:
            letter.error = "Почта недоступна · " + type(exc).__name__
            letter.due = now() + timedelta(
                seconds=min(300, 2 ** min(9, letter.attempts))
            )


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
