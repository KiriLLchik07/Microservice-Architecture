"""Shared wire types and lifecycle. No cross-service database access."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker


def now():
    return datetime.now(timezone.utc)


def uid():
    return str(uuid4())


def require(condition, detail="Нет доступа", status=403):
    if not condition:
        raise HTTPException(status, detail)


def bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
):
    require(credentials, "Войдите в кабинет", 401)
    return "Bearer " + credentials.credentials


def database(name):
    engine = create_engine(os.environ[name], pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)


def service(name, base, db, init, tick, prefix=""):
    async def work():
        while True:
            try:
                await asyncio.to_thread(tick)
            except Exception:
                logging.exception("Ошибка фоновой доставки")
            await asyncio.sleep(1)

    @asynccontextmanager
    async def lifecycle(app):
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
    def health():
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


class Event(Schema):
    eventId: str
    type: Literal[
        "ApplicationSubmitted",
        "ApplicationWithdrawn",
        "DecisionRecorded",
        "SpeakerQuestionPosted",
        "ParticipationConfirmed",
        "ParticipationDeclined",
    ]
    schemaVersion: Literal[1] = 1
    applicationId: str
    editionId: str
    sequence: int = Field(gt=0)
    occurredAt: AwareDatetime
    payload: dict

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, payload, info):
        model = {
            "DecisionRecorded": DecisionPayload,
            "ParticipationConfirmed": ConfirmationPayload,
        }.get(info.data.get("type"), Payload)
        p = model.model_validate(payload)
        if isinstance(p, ConfirmationPayload) and (
            p.authors[0] != p.owner or len(set(p.authors)) != len(p.authors)
        ):
            raise ValueError("Проверьте авторов")
        return p.model_dump(exclude_none=True)
