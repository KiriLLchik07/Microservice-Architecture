from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import JSON, DateTime, UniqueConstraint, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from selection.domain.state import Snapshot, State
from shared.contracts import Json
from shared.database import database
from shared.errors import required
from shared.utils import now, uid

db = database("SELECTION_DB")


class Base(DeclarativeBase):
    """Объединяет ORM-модели базы сервиса заявок."""

    pass


class Application(Base):
    """Хранит состояние заявки, её версию и номер последнего исходящего события."""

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
    """Хранит результат команды для безопасной обработки повторного запроса."""

    __tablename__ = "command_receipts"
    actor: Mapped[str] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    result: Mapped[Json] = mapped_column(JSON)


class Outbox(Base):
    """Хранит исходящее событие, порядок его отправки и состояние доставки."""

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


def load(db_session: Session, id: str, lock: bool = False) -> Application:
    """Загружает заявку и при необходимости блокирует её строку до конца транзакции."""
    return required(
        db_session.get(Application, id, with_for_update=lock), "Заявка не найдена", 404
    )


def snapshot(row: Application) -> Snapshot:
    """Собирает состояние заявки и данные её записи в один словарь."""
    return Snapshot(
        **row.state,
        id=row.id,
        version=row.version,
        owner=row.owner,
        updated=row.updated.isoformat(),
    )


def to_state(application: Snapshot) -> State:
    """Отделяет сохраняемое состояние заявки от метаданных строки БД."""
    return State(
        status=application["status"],
        draft=application["draft"],
        revisions=application["revisions"],
        current=application["current"],
        pending=application["pending"],
        assignments=application["assignments"],
        conflicts=application["conflicts"],
        reviews=application["reviews"],
        messages=application["messages"],
        decision=application["decision"],
        history=application["history"],
    )


def list_for_edition(db_session: Session, edition_id: str) -> Sequence[Application]:
    return db_session.scalars(
        select(Application)
        .where(Application.edition == edition_id)
        .order_by(Application.updated.desc())
    ).all()


def outgoing_events(db_session: Session, application_id: str) -> Sequence[Outbox]:
    return db_session.scalars(
        select(Outbox)
        .where(Outbox.application == application_id)
        .order_by(Outbox.sequence)
    ).all()
