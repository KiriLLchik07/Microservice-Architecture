import hmac

from core.infrastructure import accounts
from core.infrastructure.models import Account
from platform_storage.database import db
from shared.contracts import Json
from shared.errors import require

from .passwords import password
from .sessions import issue_session


def login(user: str, plain_password: str) -> str:
    """Проверяет учётные данные и создаёт токен сессии."""
    with db.begin() as db_session:
        account = accounts.find_account(db_session, user)
        salt, expected = account.password.split(".") if account else ("unknown", "-")
        require(
            hmac.compare_digest(password(plain_password, salt), expected),
            "Неверный логин или пароль",
            401,
        )
        return issue_session(db_session, user)


def profile(user: Account) -> Json:
    """Возвращает профиль пользователя и доступные ему выпуски."""
    with db() as db_session:
        editions = accounts.available_editions(db_session, user)
        return dict(
            id=user.id,
            name=user.name,
            editions=[dict(id=edition.id, name=edition.name) for edition in editions],
        )
