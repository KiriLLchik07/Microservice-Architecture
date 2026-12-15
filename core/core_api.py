"""Сборка HTTP API ядра и запуск фоновой постановки писем в очередь."""

from platform_storage import mail_queue
from platform_storage.database import Base, db
from shared.web import service

from . import bootstrap
from .authentication import api as authentication
from .editions import api as editions
from .events import api as events
from .notifications import api as notifications
from .program import api as program
from .registration import api as registration

app = service(
    "Ядро конференции", Base, db, bootstrap.seed, mail_queue.enqueue_due, prefix="/core"
)


for feature in (registration, authentication, editions, events, program, notifications):
    app.include_router(feature.router)
