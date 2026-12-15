from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, Field

from core.authentication.dependencies import Actor, machine
from shared.contracts import Context, Schema

from . import service

router = APIRouter(tags=["Выпуски и события отбора"])


class Deadline(Schema):
    """Описывает новый срок приёма заявок и причину его изменения."""

    deadline: AwareDatetime
    reason: str = Field(min_length=1, max_length=500)


@router.get(
    "/internal/v1/editions/{editionId}/selection-context",
    dependencies=[Depends(machine)],
)
@router.get("/core/editions/{editionId}")
def context(editionId: str, user: Actor) -> Context:
    """Возвращает права пользователя и условия отбора для указанного выпуска."""
    return service.selection_context(editionId, user)


@router.post("/core/editions/{editionId}/deadline")
def deadline(editionId: str, body: Deadline, user: Actor) -> dict[str, datetime]:
    """Изменяет срок приёма заявок и записывает причину в историю."""
    return {
        "deadline": service.change_deadline(editionId, user, body.deadline, body.reason)
    }
