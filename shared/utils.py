from datetime import datetime, timezone
from uuid import uuid4


def now() -> datetime:
    return datetime.now(timezone.utc)


def uid() -> str:
    return str(uuid4())


def aware(dt: datetime) -> datetime:
    """Добавляет часовой пояс UTC к дате без часового пояса."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
