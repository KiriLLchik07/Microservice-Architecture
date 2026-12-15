from datetime import timedelta

import httpx
from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session, aliased

from selection.domain.state import Snapshot
from selection.domain.submissions import current
from shared.contracts import Event, EventKind, Json
from shared.utils import now, uid

from .core_client import HEADERS, URL
from .repository import Application, Outbox, db


def enqueue(
    db_session: Session, row: Application, application: Snapshot, kind: EventKind
) -> None:
    """Формирует интеграционное событие и добавляет его в outbox."""
    row.sequence += 1
    content = current(application)
    payload: Json = dict(owner=application["owner"], revisionId=application["current"])
    if kind == "DecisionRecorded":
        payload["result"] = application["status"]
    if kind == "ParticipationConfirmed":
        payload.update(
            title=content["title"],
            duration=content["duration"],
            description=content["publicDescription"],
            authors=[application["owner"], *content["coauthors"]],
        )
    event = Event(
        eventId=uid(),
        applicationId=row.id,
        editionId=row.edition,
        type=kind,
        sequence=row.sequence,
        occurredAt=now(),
        payload=payload,
    )
    db_session.add(
        Outbox(
            id=event.eventId,
            application=row.id,
            sequence=row.sequence,
            body=event.model_dump(mode="json"),
        )
    )


def send(body: Json) -> httpx.Response:
    """Отправляет событие в ядро по HTTP со служебным токеном."""
    return httpx.post(
        URL + "/internal/v1/selection-events", json=body, headers=HEADERS, timeout=2
    )


def publish() -> None:
    """Доставляет события по порядку в рамках заявки и планирует повторы при сбоях."""
    earlier = aliased(Outbox)
    blocked = exists().where(
        earlier.application == Outbox.application,
        earlier.sequence < Outbox.sequence,
        earlier.sent.is_(False),
    )
    with db() as db_session:
        ids = db_session.scalars(
            select(Outbox.id)
            .where(Outbox.sent.is_(False), Outbox.due <= now(), ~blocked)
            .order_by(Outbox.due)
            .limit(20)
        ).all()
    for eid in ids:
        with db.begin() as db_session:
            outbox_entry = db_session.scalar(
                select(Outbox)
                .where(Outbox.id == eid, Outbox.sent.is_(False))
                .with_for_update(skip_locked=True)
            )
            if not outbox_entry:
                continue
            outbox_entry.attempts += 1
            try:
                response = send(outbox_entry.body)
                if response.status_code == 409:
                    missing = response.json().get("detail", {})
                    if isinstance(missing, dict) and isinstance(
                        missing.get("expected"), int
                    ):
                        db_session.execute(
                            update(Outbox)
                            .where(
                                Outbox.application == outbox_entry.application,
                                Outbox.sequence >= missing["expected"],
                                Outbox.sequence < outbox_entry.sequence,
                            )
                            .values(sent=False, due=now())
                        )
                response.raise_for_status()
                outbox_entry.sent = True
                outbox_entry.error = None
            except (httpx.HTTPError, ValueError) as exc:
                outbox_entry.error = type(exc).__name__
                outbox_entry.due = now() + timedelta(
                    seconds=min(60, 2 ** min(6, outbox_entry.attempts))
                )
