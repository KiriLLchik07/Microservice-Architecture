from sqlalchemy.orm import Session

from .storage import Letter

subjects = {
    "ApplicationSubmitted": "Заявка на доклад получена",
    "DecisionRecorded": "Комитет принял решение по заявке",
    "SpeakerQuestionPosted": "Новый вопрос от комитета",
    "ParticipationConfirmed": "Участие подтверждено",
    "ParticipationDeclined": "Отказ от участия принят",
    "ApplicationWithdrawn": "Заявка отозвана",
}


def notify(s: Session, edition: str, user: str, subject: str) -> None:
    """Добавляет письмо для пользователя в очередь уведомлений выпуска."""
    s.add(Letter(edition=edition, recipient=user, subject=subject))
