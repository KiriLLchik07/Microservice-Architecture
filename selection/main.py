"""Сборка HTTP API сервиса заявок и запуск доставки событий."""

from shared.web import service

from .api import committee, discussions, reading, submissions
from .infrastructure import publisher
from .infrastructure.repository import Base, db

app = service("Отбор докладов", Base, db, lambda: None, publisher.publish)
for feature in (reading, submissions, committee, discussions):
    app.include_router(feature.router)
