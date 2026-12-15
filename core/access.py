import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from common import Context, bearer, now, require, required

from .storage import Account, Edition, Session, db


def aware(dt: datetime) -> datetime:
    """Добавляет часовой пояс UTC к дате без часового пояса."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def password(value: str, salt: str) -> str:
    """Вычисляет хеш пароля с солью."""
    return hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 600000).hex()


def password_hash(value: str) -> str:
    """Генерирует соль и возвращает её вместе с хешем пароля."""
    salt = secrets.token_hex(16)
    return salt + "." + password(value, salt)


def digest(token: str) -> str:
    """Вычисляет хеш токена сессии для поиска в базе."""
    return hashlib.sha256(token.encode()).hexdigest()


def login(s: DBSession, user: str, pwd: str) -> str:
    """Проверяет учётные данные и создаёт токен сессии."""
    a = s.get(Account, user)
    salt, expected = a.password.split(".") if a else ("unknown", "-")
    require(
        hmac.compare_digest(password(pwd, salt), expected),
        "Неверный логин или пароль",
        401,
    )
    return issue_session(s, user)


def issue_session(s: DBSession, user: str) -> str:
    """Создаёт сессию на 12 часов и возвращает её токен."""
    token = secrets.token_urlsafe(32)
    s.add(Session(digest=digest(token), user=user, expires=now() + timedelta(hours=12)))
    return token


def identity(authorization: str = Depends(bearer)) -> Account:
    """Находит пользователя по действующему токену сессии."""
    with db() as s:
        session = required(
            s.get(Session, digest(authorization.removeprefix("Bearer "))),
            "Войдите в кабинет",
            401,
        )
        require(
            aware(session.expires) > now(),
            "Войдите в кабинет",
            401,
        )
        return required(s.get(Account, session.user), "Войдите в кабинет", 401)


Actor = Annotated[Account, Depends(identity)]


def machine(x_service_token: str = Header(default="")) -> None:
    """Проверяет служебный токен входящего запроса."""
    require(
        hmac.compare_digest(x_service_token, os.environ["SERVICE_TOKEN"]),
        "Нет доступа к служебному API",
    )


def edition(
    s: DBSession, id: str, actor: Account, role: str | None = None, lock: bool = False
) -> Edition:
    """Находит выпуск, проверяет права пользователя и при необходимости блокирует запись."""
    roles = actor.roles.get(id, [])
    require(roles and (role is None or role in roles))
    e = s.get(Edition, id, with_for_update=lock)
    return required(e, "Выпуск не найден", 404)


def context(s: DBSession, e: Edition, a: Account) -> Context:
    """Формирует контекст пользователя с ролями, сроком приёма и критериями выпуска."""
    people = s.scalars(select(Account)).all()

    def members(role: str) -> dict[str, str]:
        """Возвращает идентификаторы и имена участников выпуска с указанной ролью."""
        return {p.id: p.name for p in people if role in p.roles.get(e.id, [])}

    return Context(
        editionId=e.id,
        name=a.name,
        user=a.id,
        roles=a.roles[e.id],
        deadline=aware(e.deadline),
        timezone=e.timezone,
        criteria=e.criteria,
        criteriaVersion=1,
        authors={} if "support" in a.roles[e.id] else members("speaker"),
        reviewers=members("reviewer")
        if set(a.roles[e.id]) & {"coordinator", "chair", "reviewer"}
        else {},
    )
