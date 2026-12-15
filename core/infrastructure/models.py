from datetime import datetime

from sqlalchemy import JSON, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from platform_storage.database import Base
from shared.contracts import Json


class Account(Base):
    """Хранит учётную запись, хеш пароля и роли пользователя по выпускам."""

    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    roles: Mapped[dict[str, list[str]]] = mapped_column(JSON)
    password: Mapped[str]


class Session(Base):
    """Хранит хеш токена сессии, пользователя и срок действия."""

    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user: Mapped[str]
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Edition(Base):
    """Хранит настройки выпуска, опубликованную программу и историю изменений."""

    __tablename__ = "editions"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str]
    criteria: Mapped[list[str]] = mapped_column(JSON)
    published: Mapped[list[Json]] = mapped_column(JSON, default=list)
    changes: Mapped[list[Json]] = mapped_column(JSON, default=list)


class Inbox(Base):
    """Хранит обработанное событие для проверки повторной доставки."""

    __tablename__ = "inbox"
    id: Mapped[str] = mapped_column(primary_key=True)
    body: Mapped[Json] = mapped_column(JSON)


class Talk(Base):
    """Хранит состояние доклада, историю событий и сведения для программы."""

    __tablename__ = "talks"
    id: Mapped[str] = mapped_column(primary_key=True)
    edition: Mapped[str] = mapped_column(index=True)
    speaker: Mapped[str]
    sequence: Mapped[int] = mapped_column(default=0)
    status: Mapped[str]
    public: Mapped[Json | None] = mapped_column(JSON)
    slot: Mapped[str | None]
    history: Mapped[list[Json]] = mapped_column(JSON, default=list)
