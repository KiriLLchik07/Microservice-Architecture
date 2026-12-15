from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from core.editions.service import get_edition
from core.infrastructure.models import Account, Edition, Talk
from core.notifications.service import notify
from platform_storage.database import db
from shared.contracts import Event, Json
from shared.errors import require, required
from shared.utils import now

from .repository import letters_for_edition, plan


def apply(db_session: Session, talk: Talk, event: Event) -> None:
    """Обновляет сведения о докладе при подтверждении участия или отказе."""
    if event.type == "ParticipationConfirmed":
        payload = event.payload
        talk.public = dict(
            id=talk.id,
            title=payload["title"],
            duration=payload.get("duration", 30),
            description=payload["description"],
            authors=[
                required(db_session.get(Account, user_id)).name
                for user_id in payload["authors"]
            ],
        )
        talk.status = "confirmed"
    elif event.type == "ParticipationDeclined":
        talk.status = "declined"
        talk.slot = None


def schedule(
    db_session: Session, edition: Edition, id: str, slot: str | None, actor: str
) -> None:
    """Назначает или освобождает время подтверждённого доклада и сохраняет историю изменения."""
    talk = required(db_session.get(Talk, id), "Доклад не подтверждён", 409)
    require(
        talk.edition == edition.id and talk.status == "confirmed",
        "Доклад не подтверждён",
        409,
    )
    if slot:
        start = datetime.fromisoformat(slot)
        end = start + timedelta(minutes=required(talk.public).get("duration", 30))
        for other in plan(db_session, edition):
            if other.id == id or not other.slot:
                continue
            other_start = datetime.fromisoformat(other.slot)
            other_end = other_start + timedelta(
                minutes=required(other.public).get("duration", 30)
            )
            require(end <= other_start or start >= other_end, "Время уже занято", 409)
    edition.changes = [
        *edition.changes,
        dict(
            actor=actor,
            at=now().isoformat(),
            action="schedule",
            talk=id,
            before=talk.slot,
            after=slot,
        ),
    ]
    talk.slot = slot


def publish(db_session: Session, edition: Edition, actor: str) -> None:
    """Публикует подтверждённые доклады со временем и ставит уведомления об изменениях в очередь."""
    snapshot = [
        {**talk.public, "slot": talk.slot}
        for talk in plan(db_session, edition)
        if talk.status == "confirmed" and talk.slot and talk.public
    ]
    if edition.published == snapshot:
        return
    before = {talk["id"]: talk for talk in edition.published}
    after = {talk["id"]: talk for talk in snapshot}
    for key in before.keys() | after.keys():
        if before.get(key) != after.get(key):
            notify(
                db_session,
                edition.id,
                required(db_session.get(Talk, key)).speaker,
                "Изменилась программа конференции",
            )
    edition.changes = [
        *edition.changes,
        dict(
            actor=actor,
            at=now().isoformat(),
            action="publish",
            before=edition.published,
        ),
    ]
    edition.published = snapshot


def public(edition_id: str) -> Json:
    """Возвращает опубликованную программу выпуска."""
    with db() as db_session:
        edition = db_session.get(Edition, edition_id)
        edition = required(edition, "Нет выпуска", 404)
        return dict(
            name=edition.name, timezone=edition.timezone, talks=edition.published
        )


def operations(edition_id: str, user: Account) -> Json:
    """Возвращает рабочий план и состояние писем организатору или координатору."""
    with db() as db_session:
        edition = get_edition(db_session, edition_id, user)
        require(set(user.roles[edition_id]) & {"organizer", "coordinator"})
        return dict(
            talks=[
                dict(
                    id=talk.id,
                    speaker=talk.speaker,
                    status=talk.status,
                    history=talk.history,
                    slot=talk.slot,
                    public=talk.public,
                )
                for talk in plan(db_session, edition)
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
                for letter in letters_for_edition(db_session, edition.id)
            ],
        )


def assign_slot(
    edition_id: str, id: str, slot: datetime | None, user: Account
) -> dict[str, bool]:
    """Назначает или освобождает время выступления по запросу организатора."""
    with db.begin() as db_session:
        edition = get_edition(db_session, edition_id, user, "organizer", True)
        schedule(
            db_session,
            edition,
            id,
            slot.astimezone(timezone.utc).isoformat() if slot else None,
            user.id,
        )
        return {"ok": True}


def publish_edition(edition_id: str, user: Account) -> list[Json]:
    """Публикует рабочую программу и возвращает её публичную версию."""
    with db.begin() as db_session:
        edition = get_edition(db_session, edition_id, user, "organizer", True)
        publish(db_session, edition, user.id)
        return edition.published
