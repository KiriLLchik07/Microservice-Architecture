"""Shared wire types and lifecycle. No cross-service database access."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Literal, TypeVar
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
)
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

Json = dict[str, Any]
T = TypeVar("T")


def now() -> datetime:
    return datetime.now(timezone.utc)


def uid() -> str:
    return str(uuid4())


def require(
    condition: object, detail: object = "Нет доступа", status: int = 403
) -> None:
    if not condition:
        raise HTTPException(status, detail)


def required(value: T | None, detail: str = "Нет доступа", status: int = 403) -> T:
    if value is None:
        raise HTTPException(status, detail)
    return value


def bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> str:
    credentials = required(credentials, "Войдите в кабинет", 401)
    return "Bearer " + credentials.credentials


def database(name: str) -> sessionmaker[Session]:
    engine = create_engine(os.environ[name], pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)


def service(
    name: str,
    base: type[DeclarativeBase],
    db: sessionmaker[Session],
    init: Callable[[], None],
    tick: Callable[[], None],
    prefix: str = "",
) -> FastAPI:
    async def work() -> None:
        while True:
            try:
                await asyncio.to_thread(tick)
            except Exception:
                logging.exception("Ошибка фоновой доставки")
            await asyncio.sleep(1)

    @asynccontextmanager
    async def lifecycle(app: FastAPI) -> AsyncIterator[None]:
        base.metadata.create_all(db.kw["bind"])
        init()
        task = asyncio.create_task(work()) if os.getenv("WORKERS", "1") == "1" else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(
        title=name,
        version="1.0",
        lifespan=lifecycle,
        docs_url=prefix + "/docs",
        openapi_url=prefix + "/openapi.json",
    )

    @app.get("/health")
    def health() -> dict[str, bool]:
        with db() as s:
            s.execute(text("select 1"))
        return {"ok": True}

    return app


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Context(Schema):
    editionId: str
    user: str
    name: str
    roles: list[str]
    deadline: AwareDatetime
    timezone: str
    criteria: list[str]
    criteriaVersion: int
    reviewers: dict[str, str]
    authors: dict[str, str]


class Payload(Schema):
    owner: str = Field(min_length=1)
    revisionId: str = Field(min_length=1)


class DecisionPayload(Payload):
    result: Literal["accepted", "rejected"]


class ConfirmationPayload(Payload):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(max_length=3000)
    authors: list[str] = Field(min_length=1, max_length=11)
    duration: int | None = Field(default=None, ge=5, le=180)


EventKind = Literal[
    "ApplicationSubmitted",
    "ApplicationWithdrawn",
    "DecisionRecorded",
    "SpeakerQuestionPosted",
    "ParticipationConfirmed",
    "ParticipationDeclined",
]


class Event(Schema):
    eventId: str
    type: EventKind
    schemaVersion: Literal[1] = 1
    applicationId: str
    editionId: str
    sequence: int = Field(gt=0)
    occurredAt: AwareDatetime
    payload: Json

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, payload: Json, info: ValidationInfo) -> Json:
        models: dict[str, type[Payload]] = {
            "DecisionRecorded": DecisionPayload,
            "ParticipationConfirmed": ConfirmationPayload,
        }
        model = models.get(info.data.get("type", ""), Payload)
        p = model.model_validate(payload)
        if isinstance(p, ConfirmationPayload) and (
            p.authors[0] != p.owner or len(set(p.authors)) != len(p.authors)
        ):
            raise ValueError("Проверьте авторов")
        return p.model_dump(exclude_none=True)
