import asyncio
import logging
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .errors import DomainError, required


def bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> str:
    credentials = required(credentials, "Войдите в кабинет", 401)
    return "Bearer " + credentials.credentials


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

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, error: DomainError) -> JSONResponse:
        return JSONResponse(status_code=error.status, content={"detail": error.detail})

    @app.get("/health")
    def health() -> dict[str, bool]:
        with db() as db_session:
            db_session.execute(text("select 1"))
        return {"ok": True}

    return app
