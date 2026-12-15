from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import StringConstraints

from shared.contracts import Json, Schema
from shared.web import bearer

from . import service, sessions
from .dependencies import Actor

router = APIRouter(prefix="/core", tags=["Аккаунты и сессии"])


class Login(Schema):
    """Описывает учётные данные для входа в кабинет."""

    login: Annotated[str, StringConstraints(to_lower=True, min_length=1, max_length=40)]
    password: Annotated[
        str, StringConstraints(strip_whitespace=False, min_length=1, max_length=256)
    ]


@router.post("/login")
def login(body: Login) -> dict[str, str]:
    """Выполняет вход и возвращает токен пользовательской сессии."""
    return {"token": service.login(body.login, body.password)}


@router.post("/logout")
def logout(user: Actor, authorization: str = Depends(bearer)) -> dict[str, bool]:
    """Завершает текущую пользовательскую сессию."""
    sessions.revoke(authorization.removeprefix("Bearer "))
    return {"ok": True}


@router.get("/me")
def me(user: Actor) -> Json:
    """Возвращает профиль пользователя и доступные ему выпуски."""
    return service.profile(user)
