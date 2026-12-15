from datetime import datetime

from sqlalchemy import JSON, DateTime, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from common import database, now, uid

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
    state: Mapped[dict] = mapped_column(JSON)
    updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class Receipt(Base):
    """Хранит результат команды для безопасной обработки повторного запроса."""
    __tablename__ = "command_receipts"
    actor: Mapped[str] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    result: Mapped[dict] = mapped_column(JSON)


class Outbox(Base):
    """Хранит исходящее событие, порядок его отправки и состояние доставки."""
    __tablename__ = "outbox"
    __table_args__ = (UniqueConstraint("application", "sequence"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    application: Mapped[str] = mapped_column(index=True)
    sequence: Mapped[int]
    body: Mapped[dict] = mapped_column(JSON)
    sent: Mapped[bool] = mapped_column(default=False, index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    error: Mapped[str | None]
