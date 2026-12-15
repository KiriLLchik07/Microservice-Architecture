"""Conference settings and the internal contract with selection."""

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, Field

from common import Context, Event, Schema, now

from . import access, crm
from .access import Actor
from .storage import db

router = APIRouter(tags=["Выпуски и события отбора"])


class Deadline(Schema):
    """Описывает новый срок приёма заявок и причину его изменения."""

    deadline: AwareDatetime
    reason: str = Field(min_length=1, max_length=500)


@router.get(
    "/internal/v1/editions/{editionId}/selection-context",
    dependencies=[Depends(access.machine)],
)
@router.get("/core/editions/{editionId}")
def context(editionId: str, user: Actor) -> Context:
    """Возвращает права пользователя и условия отбора для указанного выпуска."""
    with db() as s:
        return access.context(s, access.edition(s, editionId, user), user)


@router.post("/internal/v1/selection-events", dependencies=[Depends(access.machine)])
def events(body: Event) -> dict[str, bool]:
    """Принимает событие сервиса заявок и обрабатывает его в транзакции."""
    with db.begin() as s:
        return crm.consume(s, body)


@router.post("/core/editions/{editionId}/deadline")
def deadline(editionId: str, body: Deadline, user: Actor) -> dict[str, datetime]:
    """Изменяет срок приёма заявок и записывает причину в историю."""
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        e.changes = [
            *e.changes,
            dict(
                actor=user.id,
                action="deadline",
                at=now().isoformat(),
                before=e.deadline.isoformat(),
                **body.model_dump(mode="json"),
            ),
        ]
        e.deadline = body.deadline
        return {"deadline": e.deadline}
