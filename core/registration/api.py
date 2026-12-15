from typing import Annotated

from fastapi import APIRouter
from pydantic import Field, StringConstraints

from shared.contracts import Schema

from .service import register_speaker

router = APIRouter(prefix="/core", tags=["Аккаунты и сессии"])


class Registration(Schema):
    """Описывает данные нового спикера для выбранного выпуска."""

    login: Annotated[
        str, StringConstraints(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{2,39}$", to_lower=True)
    ]
    password: Annotated[
        str, StringConstraints(strip_whitespace=False, min_length=10, max_length=256)
    ]
    name: str = Field(min_length=2, max_length=100)
    editionId: str


@router.post("/register", status_code=201)
def register(body: Registration) -> dict[str, str]:
    """Регистрирует спикера и открывает первую сессию."""
    token = register_speaker(body.login, body.password, body.name, body.editionId)
    return {"token": token}
