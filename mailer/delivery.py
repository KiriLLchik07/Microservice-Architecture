from datetime import timedelta

from sqlalchemy import select

from platform_storage.database import db
from platform_storage.letters import Letter
from shared.utils import now

from .smtp import send


def deliver(key: str) -> None:
    """Отправляет готовое письмо по идентификатору и назначает время следующей попытки при сбое."""
    with db.begin() as db_session:
        letter = db_session.scalar(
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
