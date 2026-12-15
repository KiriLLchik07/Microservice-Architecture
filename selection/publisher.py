import os
from datetime import timedelta

import httpx
from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session, aliased

from common import Event, EventKind, Json, now, uid

from .repository import Application, Outbox, db
from .state import Snapshot
from .submissions import current

URL = os.environ["CORE_URL"]
HEADERS = {"X-Service-Token": os.environ["SERVICE_TOKEN"]}


def enqueue(s: Session, row: Application, a: Snapshot, kind: EventKind) -> None:
    """Формирует интеграционное событие и добавляет его в outbox."""
    row.sequence += 1
    content = current(a)
    payload: Json = dict(owner=a["owner"], revisionId=a["current"])
    if kind == "DecisionRecorded":
        payload["result"] = a["status"]
    if kind == "ParticipationConfirmed":
        payload.update(
            title=content["title"],
            duration=content["duration"],
            description=content["publicDescription"],
            authors=[a["owner"], *content["coauthors"]],
        )
    e = Event(
        eventId=uid(),
        applicationId=row.id,
        editionId=row.edition,
        type=kind,
        sequence=row.sequence,
        occurredAt=now(),
        payload=payload,
    )
    s.add(
        Outbox(
            id=e.eventId,
            application=row.id,
            sequence=row.sequence,
            body=e.model_dump(mode="json"),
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
    with db() as s:
        ids = s.scalars(
            select(Outbox.id)
            .where(Outbox.sent.is_(False), Outbox.due <= now(), ~blocked)
            .order_by(Outbox.due)
            .limit(20)
        ).all()
    for eid in ids:
        with db.begin() as s:
            e = s.scalar(
                select(Outbox)
                .where(Outbox.id == eid, Outbox.sent.is_(False))
                .with_for_update(skip_locked=True)
            )
            if not e:
                continue
            e.attempts += 1
            try:
                response = send(e.body)
                if response.status_code == 409:
                    missing = response.json().get("detail", {})
                    if isinstance(missing, dict) and isinstance(
                        missing.get("expected"), int
                    ):
                        s.execute(
                            update(Outbox)
                            .where(
                                Outbox.application == e.application,
                                Outbox.sequence >= missing["expected"],
                                Outbox.sequence < e.sequence,
                            )
                            .values(sent=False, due=now())
                        )
                response.raise_for_status()
                e.sent = True
                e.error = None
            except (httpx.HTTPError, ValueError) as exc:
                e.error = type(exc).__name__
                e.due = now() + timedelta(seconds=min(60, 2 ** min(6, e.attempts)))
