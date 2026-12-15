import hashlib
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session as DBSession

from core.infrastructure import accounts
from core.infrastructure.models import Account, Session
from platform_storage.database import db
from shared.errors import require, required
from shared.utils import aware, now


def digest(token: str) -> str:
    """Вычисляет хеш токена сессии для поиска в базе."""
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(db_session: DBSession, user: str) -> str:
    """Создаёт сессию на 12 часов и возвращает её токен."""
    token = secrets.token_urlsafe(32)
    db_session.add(
        Session(digest=digest(token), user=user, expires=now() + timedelta(hours=12))
    )
    return token


def identify(token: str) -> Account:
    """Находит пользователя по действующему токену сессии."""
    with db() as db_session:
        session = required(
            accounts.find_session(db_session, digest(token)),
            "Войдите в кабинет",
            401,
        )
        require(
            aware(session.expires) > now(),
            "Войдите в кабинет",
            401,
        )
        return required(
            accounts.find_account(db_session, session.user), "Войдите в кабинет", 401
        )


def revoke(token: str) -> None:
    """Завершает текущую пользовательскую сессию."""
    with db.begin() as db_session:
        session = accounts.find_session(db_session, digest(token), lock=True)
        if session:
            db_session.delete(session)
