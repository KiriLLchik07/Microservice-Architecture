"""Хранение учётных записей, сессий и списка доступных выпусков."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from .models import Account, Edition, Session


def find_account(db_session: DBSession, login: str) -> Account | None:
    return db_session.get(Account, login)


def create_speaker(
    db_session: DBSession, login: str, name: str, edition_id: str, password_hash: str
) -> None:
    db_session.add(
        Account(
            id=login, name=name, roles={edition_id: ["speaker"]}, password=password_hash
        )
    )
    db_session.flush()


def available_editions(db_session: DBSession, account: Account) -> Sequence[Edition]:
    return db_session.scalars(
        select(Edition).where(Edition.id.in_(account.roles.keys())).order_by(Edition.id)
    ).all()


def find_session(
    db_session: DBSession, token_hash: str, *, lock: bool = False
) -> Session | None:
    return db_session.get(Session, token_hash, with_for_update=lock)
