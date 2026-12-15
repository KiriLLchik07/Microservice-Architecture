from sqlalchemy.orm import DeclarativeBase

from shared.database import database

db = database("CORE_DB")


class Base(DeclarativeBase):
    """Объединяет ORM-модели базы ядра платформы."""

    pass
