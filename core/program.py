from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from common import Event, now, require, required

from .notifications import notify
from .storage import Account, Edition, Talk


def apply(s: Session, t: Talk, event: Event) -> None:
    """Обновляет сведения о докладе при подтверждении участия или отказе."""
    if event.type == "ParticipationConfirmed":
        p = event.payload
        t.public = dict(
            id=t.id,
            title=p["title"],
            duration=p.get("duration", 30),
            description=p["description"],
            authors=[required(s.get(Account, u)).name for u in p["authors"]],
        )
        t.status = "confirmed"
    elif event.type == "ParticipationDeclined":
        t.status = "declined"
        t.slot = None


def plan(s: Session, e: Edition) -> Sequence[Talk]:
    """Возвращает доклады выпуска в порядке запланированного времени."""
    return s.scalars(
        select(Talk).where(Talk.edition == e.id).order_by(Talk.slot, Talk.id)
    ).all()


def schedule(s: Session, e: Edition, id: str, slot: str | None, actor: str) -> None:
    """Назначает или освобождает время подтверждённого доклада и сохраняет историю изменения."""
    t = required(s.get(Talk, id), "Доклад не подтверждён", 409)
    require(
        t.edition == e.id and t.status == "confirmed",
        "Доклад не подтверждён",
        409,
    )
    if slot:
        start = datetime.fromisoformat(slot)
        end = start + timedelta(minutes=required(t.public).get("duration", 30))
        for other in plan(s, e):
            if other.id == id or not other.slot:
                continue
            other_start = datetime.fromisoformat(other.slot)
            other_end = other_start + timedelta(
                minutes=required(other.public).get("duration", 30)
            )
            require(end <= other_start or start >= other_end, "Время уже занято", 409)
    e.changes = [
        *e.changes,
        dict(
            actor=actor,
            at=now().isoformat(),
            action="schedule",
            talk=id,
            before=t.slot,
            after=slot,
        ),
    ]
    t.slot = slot


def publish(s: Session, e: Edition, actor: str) -> None:
    """Публикует подтверждённые доклады со временем и ставит уведомления об изменениях в очередь."""
    snapshot = [
        {**t.public, "slot": t.slot}
        for t in plan(s, e)
        if t.status == "confirmed" and t.slot and t.public
    ]
    if e.published == snapshot:
        return
    before = {t["id"]: t for t in e.published}
    after = {t["id"]: t for t in snapshot}
    for key in before.keys() | after.keys():
        if before.get(key) != after.get(key):
            notify(
                s,
                e.id,
                required(s.get(Talk, key)).speaker,
                "Изменилась программа конференции",
            )
    e.changes = [
        *e.changes,
        dict(actor=actor, at=now().isoformat(), action="publish", before=e.published),
    ]
    e.published = snapshot
