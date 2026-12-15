from typing import Literal

from pydantic import Field

from common import Context, EventKind, Schema, now, require

from .reviews import assigned
from .state import MessageRecord, Snapshot
from .submissions import in_review, staff


class Message(Schema):
    """Описывает сообщение по версии заявки и задаёт его аудиторию."""

    revisionId: str
    audience: Literal["internal", "speaker"]
    text: str = Field(min_length=1, max_length=3000)


def post(a: Snapshot, c: Context, data: Message) -> EventKind | None:
    """Публикует сообщение и формирует событие, если вопрос адресован спикеру."""
    in_review(a)
    speaker = c.user == a["owner"] and "speaker" in c.roles
    require(
        (speaker and data.audience == "speaker")
        or assigned(a, c)
        or staff(a, c, "chair")
        or staff(a, c, "coordinator")
    )
    require(data.revisionId == a["current"], "Версия изменилась", 412)
    a["messages"].append(
        MessageRecord(
            text=data.text,
            revisionId=data.revisionId,
            audience=data.audience,
            by=c.user,
            fromSpeaker=speaker,
            at=now().isoformat(),
        )
    )
    if not speaker and data.audience == "speaker":
        return "SpeakerQuestionPosted"
    return None
