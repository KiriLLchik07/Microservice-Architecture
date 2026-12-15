from datetime import datetime

from sqlalchemy import JSON, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from common import Json, database, now, uid

db = database("CORE_DB")


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    roles: Mapped[dict[str, list[str]]] = mapped_column(JSON)
    password: Mapped[str]


class Session(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user: Mapped[str]
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Edition(Base):
    __tablename__ = "editions"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str]
    criteria: Mapped[list[str]] = mapped_column(JSON)
    published: Mapped[list[Json]] = mapped_column(JSON, default=list)
    changes: Mapped[list[Json]] = mapped_column(JSON, default=list)


class Inbox(Base):
    __tablename__ = "inbox"
    id: Mapped[str] = mapped_column(primary_key=True)
    body: Mapped[Json] = mapped_column(JSON)


class Talk(Base):
    __tablename__ = "talks"
    id: Mapped[str] = mapped_column(primary_key=True)
    edition: Mapped[str] = mapped_column(index=True)
    speaker: Mapped[str]
    sequence: Mapped[int] = mapped_column(default=0)
    status: Mapped[str]
    public: Mapped[Json | None] = mapped_column(JSON)
    slot: Mapped[str | None]
    history: Mapped[list[Json]] = mapped_column(JSON, default=list)


class Letter(Base):
    __tablename__ = "letters"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    edition: Mapped[str]
    recipient: Mapped[str]
    subject: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    sent: Mapped[bool] = mapped_column(default=False)
