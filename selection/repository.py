from datetime import datetime

from sqlalchemy import JSON, DateTime, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from common import Json, database, now, required, uid

from .state import Snapshot, State

db = database("SELECTION_DB")


class Base(DeclarativeBase):
    pass


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    edition: Mapped[str] = mapped_column(index=True)
    owner: Mapped[str] = mapped_column(index=True)
    version: Mapped[int] = mapped_column(default=0)
    sequence: Mapped[int] = mapped_column(default=0)
    state: Mapped[State] = mapped_column(JSON)
    updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class Receipt(Base):
    __tablename__ = "command_receipts"
    actor: Mapped[str] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    result: Mapped[Json] = mapped_column(JSON)


class Outbox(Base):
    __tablename__ = "outbox"
    __table_args__ = (UniqueConstraint("application", "sequence"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    application: Mapped[str] = mapped_column(index=True)
    sequence: Mapped[int]
    body: Mapped[Json] = mapped_column(JSON)
    sent: Mapped[bool] = mapped_column(default=False, index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    error: Mapped[str | None]


def load(s: Session, id: str, lock: bool = False) -> Application:
    return required(
        s.get(Application, id, with_for_update=lock), "Заявка не найдена", 404
    )


def snapshot(row: Application) -> Snapshot:
    return Snapshot(
        **row.state,
        id=row.id,
        version=row.version,
        owner=row.owner,
        updated=row.updated.isoformat(),
    )


def to_state(a: Snapshot) -> State:
    return State(
        status=a["status"],
        draft=a["draft"],
        revisions=a["revisions"],
        current=a["current"],
        pending=a["pending"],
        assignments=a["assignments"],
        conflicts=a["conflicts"],
        reviews=a["reviews"],
        messages=a["messages"],
        decision=a["decision"],
        history=a["history"],
    )
