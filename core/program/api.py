from fastapi import APIRouter
from pydantic import AwareDatetime

from core.authentication.dependencies import Actor
from shared.contracts import Json, Schema

from . import service

router = APIRouter(tags=["Программа и подготовка"])


class Slot(Schema):
    """Описывает время выступления или снятие доклада с расписания."""

    slot: AwareDatetime | None


@router.get("/core/program/{editionId}")
def public(editionId: str) -> Json:
    """Возвращает опубликованную программу выпуска."""
    return service.public(editionId)


@router.get("/core/editions/{editionId}/operations")
def operations(editionId: str, user: Actor) -> Json:
    """Возвращает рабочий план и состояние писем организатору или координатору."""
    return service.operations(editionId, user)


@router.post("/core/editions/{editionId}/slots/{id}")
def slots(editionId: str, id: str, body: Slot, user: Actor) -> dict[str, bool]:
    """Назначает или освобождает время выступления по запросу организатора."""
    return service.assign_slot(editionId, id, body.slot, user)


@router.post("/core/editions/{editionId}/publish")
def publish(editionId: str, user: Actor) -> list[Json]:
    """Публикует рабочую программу и возвращает её публичную версию."""
    return service.publish_edition(editionId, user)
