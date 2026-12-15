"""Scheduling, publication and operator views."""

from datetime import timezone

from fastapi import APIRouter
from pydantic import AwareDatetime
from sqlalchemy import select

from common import Json, Schema, now, require, required

from . import access, program
from .access import Actor
from .storage import Edition, Letter, db

router = APIRouter(tags=["Программа и подготовка"])


class Slot(Schema):
    """Описывает время выступления или снятие доклада с расписания."""

    slot: AwareDatetime | None


@router.get("/core/program/{editionId}")
def public(editionId: str) -> Json:
    """Возвращает опубликованную программу выпуска."""
    with db() as s:
        e = s.get(Edition, editionId)
        e = required(e, "Нет выпуска", 404)
        return dict(name=e.name, timezone=e.timezone, talks=e.published)


@router.get("/core/editions/{editionId}/operations")
def operations(editionId: str, user: Actor) -> Json:
    """Возвращает рабочий план и состояние писем организатору или координатору."""
    with db() as s:
        e = access.edition(s, editionId, user)
        require(set(user.roles[editionId]) & {"organizer", "coordinator"})
        return dict(
            talks=[
                dict(
                    id=t.id,
                    speaker=t.speaker,
                    status=t.status,
                    history=t.history,
                    slot=t.slot,
                    public=t.public,
                )
                for t in program.plan(s, e)
            ],
            letters=[
                dict(
                    id=letter.id,
                    recipient=letter.recipient,
                    subject=letter.subject,
                    error=letter.error,
                    attempts=letter.attempts,
                    sent=letter.sent,
                )
                for letter in s.scalars(select(Letter).where(Letter.edition == e.id))
            ],
        )


@router.post("/core/editions/{editionId}/slots/{id}")
def slots(editionId: str, id: str, body: Slot, user: Actor) -> dict[str, bool]:
    """Назначает или освобождает время выступления по запросу организатора."""
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        program.schedule(
            s,
            e,
            id,
            body.slot.astimezone(timezone.utc).isoformat() if body.slot else None,
            user.id,
        )
        return {"ok": True}


@router.post("/core/editions/{editionId}/publish")
def publish(editionId: str, user: Actor) -> list[Json]:
    """Публикует рабочую программу и возвращает её публичную версию."""
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        program.publish(s, e, user.id)
        return e.published


@router.post("/core/editions/{editionId}/letters/{id}/retry")
def retry(editionId: str, id: str, user: Actor) -> dict[str, bool]:
    """Ставит неотправленное письмо в очередь на ближайшую попытку доставки."""
    with db.begin() as s:
        access.edition(s, editionId, user, "organizer")
        letter = s.get(Letter, id, with_for_update=True)
        letter = required(letter)
        require(letter.edition == editionId)
        require(not letter.sent, "Письмо уже отправлено", 409)
        letter.due = now()
        return {"queued": True}
