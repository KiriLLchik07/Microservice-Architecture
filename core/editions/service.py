from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from core.infrastructure.models import Account, Edition
from platform_storage.database import db
from shared.contracts import Context
from shared.errors import require, required
from shared.utils import aware, now


def get_edition(
    db_session: DBSession,
    id: str,
    actor: Account,
    role: str | None = None,
    lock: bool = False,
) -> Edition:
    """Находит выпуск, проверяет права пользователя и при необходимости блокирует запись."""
    roles = actor.roles.get(id, [])
    require(roles and (role is None or role in roles))
    edition = db_session.get(Edition, id, with_for_update=lock)
    return required(edition, "Выпуск не найден", 404)


def context(db_session: DBSession, edition: Edition, account: Account) -> Context:
    """Формирует контекст пользователя с ролями, сроком приёма и критериями выпуска."""
    people = db_session.scalars(select(Account)).all()

    def members(role: str) -> dict[str, str]:
        """Возвращает идентификаторы и имена участников выпуска с указанной ролью."""
        return {
            person.id: person.name
            for person in people
            if role in person.roles.get(edition.id, [])
        }

    return Context(
        editionId=edition.id,
        name=account.name,
        user=account.id,
        roles=account.roles[edition.id],
        deadline=aware(edition.deadline),
        timezone=edition.timezone,
        criteria=edition.criteria,
        criteriaVersion=1,
        authors={} if "support" in account.roles[edition.id] else members("speaker"),
        reviewers=members("reviewer")
        if set(account.roles[edition.id]) & {"coordinator", "chair", "reviewer"}
        else {},
    )


def selection_context(edition_id: str, user: Account) -> Context:
    with db() as db_session:
        return context(db_session, get_edition(db_session, edition_id, user), user)


def change_deadline(
    edition_id: str, user: Account, deadline: datetime, reason: str
) -> datetime:
    """Изменяет срок приёма заявок и записывает причину в историю."""
    with db.begin() as db_session:
        edition = get_edition(db_session, edition_id, user, "organizer", True)
        edition.changes = [
            *edition.changes,
            dict(
                actor=user.id,
                action="deadline",
                at=now().isoformat(),
                before=edition.deadline.isoformat(),
                deadline=deadline.isoformat().replace("+00:00", "Z"),
                reason=reason,
            ),
        ]
        edition.deadline = deadline
        return edition.deadline
