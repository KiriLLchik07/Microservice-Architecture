from fastapi import APIRouter

from selection.domain import discussions
from shared.contracts import Json

from .request import Write, item

router = APIRouter()


@router.post(item + "/messages", tags=["Обсуждения"])
def messages(body: discussions.Message, command: Write) -> Json:
    """Сохраняет сообщение для спикера или внутреннее обсуждение комитета."""
    return command.execute("messages", body, discussions.post)
