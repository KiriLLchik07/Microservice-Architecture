from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from shared.utils import now, uid

from .database import Base


class Letter(Base):
    """Хранит письмо, состояние доставки и время следующей попытки."""

    __tablename__ = "letters"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    edition: Mapped[str]
    recipient: Mapped[str]
    subject: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    sent: Mapped[bool] = mapped_column(default=False)
