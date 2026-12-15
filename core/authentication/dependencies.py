import hmac
import os
from typing import Annotated

from fastapi import Depends, Header

from core.infrastructure.models import Account
from shared.errors import require
from shared.web import bearer

from .sessions import identify


def identity(authorization: str = Depends(bearer)) -> Account:
    return identify(authorization.removeprefix("Bearer "))


Actor = Annotated[Account, Depends(identity)]


def machine(x_service_token: str = Header(default="")) -> None:
    """Проверяет служебный токен входящего запроса."""
    require(
        hmac.compare_digest(x_service_token, os.environ["SERVICE_TOKEN"]),
        "Нет доступа к служебному API",
    )
