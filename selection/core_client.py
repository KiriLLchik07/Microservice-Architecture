"""Synchronous authorization and conference settings."""

import re

import httpx
from fastapi import HTTPException

from common import Context, require

from . import publisher


def context(edition: str, auth: str) -> Context:
    """Получает из ядра права пользователя и условия подачи заявок на выпуск."""
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", edition), "Неверный код выпуска", 422)
    try:
        r = httpx.get(
            f"{publisher.URL}/internal/v1/editions/{edition}/selection-context",
            headers={**publisher.HEADERS, "Authorization": auth},
            timeout=2,
        )
        if r.status_code in (401, 403, 404):
            raise HTTPException(r.status_code, "Сессия истекла или выпуск недоступен")
        r.raise_for_status()
        c = Context.model_validate(r.json())
        require(c.editionId == edition, "Неверный выпуск", 503)
        return c
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Не удалось проверить права и сроки в ядре")
