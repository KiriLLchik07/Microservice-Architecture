import hashlib
import hmac
import os
import secrets
from datetime import timedelta, timezone

from fastapi import Depends, Header
from sqlalchemy import select

from common import Context, bearer, now, require

from .storage import Account, Edition, Session, db


def aware(dt):
    """Добавляет часовой пояс UTC к дате без часового пояса."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def password(value, salt):
    """Вычисляет хеш пароля с солью."""
    return hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 600000).hex()


def seed():
    """Создаёт демонстрационные выпуски и учётные записи."""
    with db.begin() as s:
        for key, name, days in [
            ("siberia", "Сибирь · 2027", 30),
            ("ural", "Урал · 2027", 60),
        ]:
            if s.get(Edition, key):
                continue
            s.add(
                Edition(
                    id=key,
                    name=name,
                    deadline=now() + timedelta(days=days),
                    timezone="Asia/Omsk" if key == "siberia" else "Asia/Yekaterinburg",
                    criteria=["Содержание", "Польза", "Новизна"],
                )
            )
        for user, name, roles in [
            ("anna", "Анна Лебедева", ["speaker"]),
            ("ivan", "Иван Орлов", ["speaker"]),
            ("maria", "Мария Волкова", ["coordinator", "chair", "speaker"]),
            ("daria", "Дарья Власова", ["coordinator", "chair"]),
            ("oleg", "Олег Соколов", ["reviewer", "speaker"]),
            ("lena", "Елена Миронова", ["reviewer", "speaker"]),
            ("pavel", "Павел Смирнов", ["organizer"]),
            ("vera", "Вера Белова", ["support"]),
            ("max", "Максим Котов", ["chair", "coordinator", "reviewer"]),
        ]:
            if s.get(Account, user):
                continue
            salt = secrets.token_hex(16)
            mapping = {"siberia": roles} if user != "max" else {"ural": roles}
            if user in ("anna", "ivan", "pavel", "oleg", "lena"):
                mapping["ural"] = roles
            s.add(
                Account(
                    id=user,
                    name=name,
                    roles=mapping,
                    password=salt + "." + password(os.environ["DEMO_PASSWORD"], salt),
                )
            )


def digest(token):
    """Вычисляет хеш токена сессии для поиска в базе."""
    return hashlib.sha256(token.encode()).hexdigest()


def login(s, user, pwd):
    """Проверяет учётные данные и создаёт токен сессии."""
    a = s.get(Account, user)
    salt, expected = a.password.split(".") if a else ("unknown", "-")
    require(
        hmac.compare_digest(password(pwd, salt), expected),
        "Неверный логин или пароль",
        401,
    )
    token = secrets.token_urlsafe(32)
    s.add(Session(digest=digest(token), user=user, expires=now() + timedelta(hours=12)))
    return token


def identity(authorization: str = Depends(bearer)):
    """Находит пользователя по действующему токену сессии."""
    with db() as s:
        session = s.get(Session, digest(authorization.removeprefix("Bearer ")))
        require(
            authorization.startswith("Bearer ")
            and session
            and aware(session.expires) > now(),
            "Войдите в кабинет",
            401,
        )
        return s.get(Account, session.user)


def machine(x_service_token: str = Header(default="")):
    """Проверяет служебный токен входящего запроса."""
    require(
        hmac.compare_digest(x_service_token, os.environ["SERVICE_TOKEN"]),
        "Нет доступа к служебному API",
    )


def edition(s, id, actor, role=None, lock=False):
    """Находит выпуск, проверяет права пользователя и при необходимости блокирует запись."""
    roles = actor.roles.get(id, [])
    require(roles and (role is None or role in roles))
    e = s.get(Edition, id, with_for_update=lock)
    require(e, "Выпуск не найден", 404)
    return e


def context(s, e, a):
    """Формирует контекст пользователя с ролями, сроком приёма и критериями выпуска."""
    people = s.scalars(select(Account)).all()

    def members(role):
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
