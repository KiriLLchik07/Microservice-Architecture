from sqlalchemy.orm import Session

from core.editions.service import get_edition
from core.infrastructure.models import Account
from platform_storage.database import db
from platform_storage.letters import Letter
from shared.errors import require, required
from shared.utils import now

subjects = {
    "ApplicationSubmitted": "Заявка на доклад получена",
    "DecisionRecorded": "Комитет принял решение по заявке",
    "SpeakerQuestionPosted": "Новый вопрос от комитета",
    "ParticipationConfirmed": "Участие подтверждено",
    "ParticipationDeclined": "Отказ от участия принят",
    "ApplicationWithdrawn": "Заявка отозвана",
}


def notify(db_session: Session, edition: str, user: str, subject: str) -> None:
    """Добавляет письмо для пользователя в очередь уведомлений выпуска."""
    db_session.add(Letter(edition=edition, recipient=user, subject=subject))


def retry(edition_id: str, letter_id: str, user: Account) -> dict[str, bool]:
    """Ставит неотправленное письмо в очередь на ближайшую попытку доставки."""
    with db.begin() as db_session:
        get_edition(db_session, edition_id, user, "organizer")
        letter = db_session.get(Letter, letter_id, with_for_update=True)
        letter = required(letter)
        require(letter.edition == edition_id)
        require(not letter.sent, "Письмо уже отправлено", 409)
        letter.due = now()
        return {"queued": True}
