from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.infrastructure.models import Edition, Talk
from platform_storage.letters import Letter


def plan(db_session: Session, edition: Edition) -> Sequence[Talk]:
    """Возвращает доклады выпуска в порядке запланированного времени."""
    return db_session.scalars(
        select(Talk).where(Talk.edition == edition.id).order_by(Talk.slot, Talk.id)
    ).all()


def letters_for_edition(db_session: Session, edition_id: str) -> Sequence[Letter]:
    return db_session.scalars(select(Letter).where(Letter.edition == edition_id)).all()
