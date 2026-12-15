from sqlalchemy.orm import Session

from common import Event, require, required

from . import program
from .notifications import notify, subjects
from .storage import Account, Edition, Inbox, Talk


def consume(s: Session, event: Event) -> dict[str, bool]:
    # A short lock per edition also serializes publication with slot release.
    """Проверяет порядок событий, применяет событие к докладу и фиксирует его обработку."""
    edition = s.get(Edition, event.editionId, with_for_update=True)
    edition = required(edition, "Нет такого выпуска", 404)
    previous = s.get(Inbox, event.eventId)
    body = event.model_dump(mode="json")
    if previous:
        require(previous.body == body, "Идентификатор события занят", 409)
        return {"duplicate": True}
    t = s.get(Talk, event.applicationId)
    expected = t.sequence + 1 if t else 1
    require(event.sequence == expected, {"expected": expected}, 409)
    for user in event.payload.get("authors", [event.payload["owner"]]):
        account = s.get(Account, user)
        require(
            account and "speaker" in account.roles.get(edition.id, []),
            "Неизвестный автор",
            422,
        )
    if not t:
        require(event.type == "ApplicationSubmitted", "Сначала нужна подача", 409)
        t = Talk(
            id=event.applicationId,
            edition=event.editionId,
            speaker=event.payload["owner"],
            history=[],
            status="submitted",
        )
        s.add(t)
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
        require(event.type in allowed.get(t.status, set()), "Недопустимый переход", 409)
    require(
        t.edition == edition.id and t.speaker == event.payload["owner"],
        "Идентификаторы не совпадают",
        409,
    )
    if event.type == "DecisionRecorded":
        t.status = event.payload["result"]
    elif event.type == "ApplicationWithdrawn":
        t.status = "withdrawn"
    program.apply(s, t, event)
    t.sequence = event.sequence
    t.history = [
        *t.history,
        dict(type=event.type, at=body["occurredAt"], sequence=t.sequence),
    ]
    s.add(Inbox(id=event.eventId, body=body))
    notify(s, edition.id, t.speaker, subjects[event.type])
    return {"accepted": True}
