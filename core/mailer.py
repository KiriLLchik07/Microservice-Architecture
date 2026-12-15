import os
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from sqlalchemy import select

from common import now

from .storage import Letter, db


def send(letter):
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


def deliver():
    """Отправляет ожидающие письма и назначает время следующей попытки при сбое."""
    with db() as s:
        ids = s.scalars(
            select(Letter.id)
            .where(Letter.sent.is_(False), Letter.due <= now())
            .order_by(Letter.due)
            .limit(10)
        ).all()
    for key in ids:
        with db.begin() as s:
            letter = s.scalar(
                select(Letter)
                .where(Letter.id == key, Letter.sent.is_(False))
                .with_for_update(skip_locked=True)
            )
            if not letter:
                continue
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
