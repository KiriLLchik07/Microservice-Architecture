from sqlalchemy.orm import Session

from core.infrastructure.models import Account, Edition, Inbox, Talk
from core.notifications.service import notify, subjects
from core.program import service as program
from platform_storage.database import db
from shared.contracts import Event
from shared.errors import require, required


def consume(db_session: Session, event: Event) -> dict[str, bool]:
    # A short lock per edition also serializes publication with slot release.
    """Проверяет порядок событий, применяет событие к докладу и фиксирует его обработку."""
    edition = db_session.get(Edition, event.editionId, with_for_update=True)
    edition = required(edition, "Нет такого выпуска", 404)
    previous = db_session.get(Inbox, event.eventId)
    body = event.model_dump(mode="json")
    if previous:
        require(previous.body == body, "Идентификатор события занят", 409)
        return {"duplicate": True}
    talk = db_session.get(Talk, event.applicationId)
    expected = talk.sequence + 1 if talk else 1
    require(event.sequence == expected, {"expected": expected}, 409)
    for user in event.payload.get("authors", [event.payload["owner"]]):
        account = db_session.get(Account, user)
        require(
            account and "speaker" in account.roles.get(edition.id, []),
            "Неизвестный автор",
            422,
        )
    if not talk:
        require(event.type == "ApplicationSubmitted", "Сначала нужна подача", 409)
        talk = Talk(
            id=event.applicationId,
            edition=event.editionId,
            speaker=event.payload["owner"],
            history=[],
            status="submitted",
        )
        db_session.add(talk)
    else:
        allowed = {
            "submitted": {
                "ApplicationWithdrawn",
                "SpeakerQuestionPosted",
                "DecisionRecorded",
            },
            "accepted": {"ParticipationConfirmed", "ParticipationDeclined"},
            "confirmed": {"ParticipationDeclined"},
        }
        require(
            event.type in allowed.get(talk.status, set()), "Недопустимый переход", 409
        )
    require(
        talk.edition == edition.id and talk.speaker == event.payload["owner"],
        "Идентификаторы не совпадают",
        409,
    )
    if event.type == "DecisionRecorded":
        talk.status = event.payload["result"]
    elif event.type == "ApplicationWithdrawn":
        talk.status = "withdrawn"
    program.apply(db_session, talk, event)
    talk.sequence = event.sequence
    talk.history = [
        *talk.history,
        dict(type=event.type, at=body["occurredAt"], sequence=talk.sequence),
    ]
    db_session.add(Inbox(id=event.eventId, body=body))
    notify(db_session, edition.id, talk.speaker, subjects[event.type])
    return {"accepted": True}


def process_event(event: Event) -> dict[str, bool]:
    with db.begin() as db_session:
        return consume(db_session, event)
