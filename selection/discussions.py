from typing import Literal

from pydantic import Field

from common import Schema, now, require

from .reviews import assigned
from .submissions import in_review, staff


class Message(Schema):
    """Описывает сообщение по версии заявки и задаёт его аудиторию."""
    revisionId: str
    audience: Literal["internal", "speaker"]
    text: str = Field(min_length=1, max_length=3000)


def post(a, c, data):
    """Публикует сообщение и формирует событие, если вопрос адресован спикеру."""
    in_review(a)
    speaker = c.user == a["owner"] and "speaker" in c.roles
    require(
        (speaker and data["audience"] == "speaker")
        or assigned(a, c)
        or staff(a, c, "chair")
        or staff(a, c, "coordinator")
    )
    require(data["revisionId"] == a["current"], "Версия изменилась", 412)
    a["messages"].append(
        dict(**data, by=c.user, fromSpeaker=speaker, at=now().isoformat())
    )
    if not speaker and data["audience"] == "speaker":
        return "SpeakerQuestionPosted"
