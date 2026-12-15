"""Composition root for the conference core."""

from common import service

from . import accounts, bootstrap, editions, mail_queue, operations
from .storage import Base, db

app = service(
    "Ядро конференции", Base, db, bootstrap.seed, mail_queue.enqueue_due, prefix="/core"
)
app.include_router(accounts.router)
app.include_router(editions.router)
app.include_router(operations.router)
