from sqlalchemy.exc import IntegrityError

from core.authentication.passwords import password_hash
from core.authentication.sessions import issue_session
from core.infrastructure import accounts
from core.infrastructure.models import Edition
from platform_storage.database import db
from shared.errors import DomainError, require


def register_speaker(login: str, password: str, name: str, edition_id: str) -> str:
    """Создаёт спикера и первую сессию в одной транзакции."""
    require(password.strip(), "Введите пароль", 422)
    try:
        with db.begin() as db_session:
            require(db_session.get(Edition, edition_id), "Выпуск не найден", 404)
            accounts.create_speaker(
                db_session, login, name, edition_id, password_hash(password)
            )
            return issue_session(db_session, login)
    except IntegrityError:
        with db() as db_session:
            if accounts.find_account(db_session, login):
                raise DomainError(409, "Этот логин уже занят") from None
        raise
