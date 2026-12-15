"""Synchronous authorization and conference settings."""

import os
import re

import httpx

from shared.contracts import Context
from shared.errors import DomainError, require

URL = os.environ["CORE_URL"]
HEADERS = {"X-Service-Token": os.environ["SERVICE_TOKEN"]}


def get_context(edition: str, auth: str) -> Context:
    """Получает из ядра права пользователя и условия подачи заявок на выпуск."""
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", edition), "Неверный код выпуска", 422)
    try:
        response = httpx.get(
            f"{URL}/internal/v1/editions/{edition}/selection-context",
            headers={**HEADERS, "Authorization": auth},
            timeout=2,
        )
        if response.status_code in (401, 403, 404):
            raise DomainError(
                response.status_code, "Сессия истекла или выпуск недоступен"
            )
        response.raise_for_status()
        context = Context.model_validate(response.json())
        require(context.editionId == edition, "Неверный выпуск", 503)
        return context
    except (httpx.HTTPError, ValueError):
        raise DomainError(503, "Не удалось проверить права и сроки в ядре")
