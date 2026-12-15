from typing import Literal

from pydantic import Field

from shared.contracts import Context, EventKind, Schema
from shared.errors import require
from shared.utils import now

from .reviews import assigned
from .state import MessageRecord, Snapshot
from .submissions import in_review, staff


class Message(Schema):
    """Описывает сообщение по версии заявки и задаёт его аудиторию."""

    revisionId: str
    audience: Literal["internal", "speaker"]
    text: str = Field(min_length=1, max_length=3000)


def post(application: Snapshot, context: Context, data: Message) -> EventKind | None:
    """Публикует сообщение и формирует событие, если вопрос адресован спикеру."""
    in_review(application)
    speaker = context.user == application["owner"] and "speaker" in context.roles
    require(
        (speaker and data.audience == "speaker")
        or assigned(application, context)
        or staff(application, context, "chair")
        or staff(application, context, "coordinator")
    )
    require(data.revisionId == application["current"], "Версия изменилась", 412)
    application["messages"].append(
        MessageRecord(
            text=data.text,
            revisionId=data.revisionId,
            audience=data.audience,
            by=context.user,
            fromSpeaker=speaker,
            at=now().isoformat(),
        )
    )
    if not speaker and data.audience == "speaker":
        return "SpeakerQuestionPosted"
    return None
