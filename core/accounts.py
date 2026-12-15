"""Sign-up creates only speakers. Privileged roles are provisioned separately."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from common import Json, Schema, bearer, require

from . import access
from .access import Actor
from .storage import Account, Edition, Session, db

router = APIRouter(prefix="/core", tags=["Аккаунты и сессии"])


class Login(Schema):
    """Описывает учётные данные для входа в кабинет."""

    login: Annotated[str, StringConstraints(to_lower=True, min_length=1, max_length=40)]
    password: Annotated[
        str, StringConstraints(strip_whitespace=False, min_length=1, max_length=256)
    ]


class Registration(Login):
    """Описывает данные нового спикера для выбранного выпуска."""

    name: str = Field(min_length=2, max_length=100)
    editionId: str
    login: Annotated[
        str, StringConstraints(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{2,39}$", to_lower=True)
    ]
    password: Annotated[
        str, StringConstraints(strip_whitespace=False, min_length=10, max_length=256)
    ]


@router.post("/register", status_code=201)
def register(body: Registration) -> dict[str, str]:
    """Регистрирует спикера и открывает первую сессию."""
    require(body.password.strip(), "Введите пароль", 422)
    try:
        with db.begin() as s:
            require(s.get(Edition, body.editionId), "Выпуск не найден", 404)
            s.add(
                Account(
                    id=body.login,
                    name=body.name,
                    roles={body.editionId: ["speaker"]},
                    password=access.password_hash(body.password),
                )
            )
            s.flush()
            return {"token": access.issue_session(s, body.login)}
    except IntegrityError:
        with db() as s:
            if s.get(Account, body.login):
                raise HTTPException(409, "Этот логин уже занят") from None
        raise


@router.post("/login")
def login(body: Login) -> dict[str, str]:
    """Выполняет вход и возвращает токен пользовательской сессии."""
    with db.begin() as s:
        return {"token": access.login(s, body.login, body.password)}


@router.post("/logout")
def logout(user: Actor, authorization: str = Depends(bearer)) -> dict[str, bool]:
    """Завершает текущую пользовательскую сессию."""
    with db.begin() as s:
        session = s.get(Session, access.digest(authorization[7:]), with_for_update=True)
        if session:
            s.delete(session)
        return {"ok": True}


@router.get("/me")
def me(user: Actor) -> Json:
    """Возвращает профиль пользователя и доступные ему выпуски."""
    with db() as s:
        editions = s.scalars(
            select(Edition)
            .where(Edition.id.in_(user.roles.keys()))
            .order_by(Edition.id)
        )
        return dict(
            id=user.id,
            name=user.name,
            editions=[dict(id=e.id, name=e.name) for e in editions],
        )
