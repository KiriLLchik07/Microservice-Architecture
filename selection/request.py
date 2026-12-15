"""FastAPI dependencies common to application routes."""

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import Depends, Header

from common import Context, EventKind, Json, Schema, bearer

from .commands import apply
from .state import Snapshot

root = "/v1/applications"
item = root + "/{id}"
Auth = Annotated[str, Depends(bearer)]
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]


Body = TypeVar("Body", bound=Schema)


class Command:
    """Связывает команду изменения заявки с параметрами HTTP-запроса."""

    def __init__(
        self, id: str, authorization: Auth, key: Key, if_match: str = Header()
    ) -> None:
        """Запоминает идентификатор заявки, авторизацию, ключ повтора и ожидаемую версию."""
        self.id = id
        self.auth = authorization
        self.key = key
        self.match = if_match

    def execute(
        self,
        action: str,
        body: Body,
        handler: Callable[[Snapshot, Context, Body], EventKind | None],
    ) -> Json:
        """Передаёт проверенное тело запроса и его обработчик на выполнение в транзакции."""
        return apply(
            self.id,
            self.auth,
            self.key,
            self.match,
            action,
            body,
            lambda a, c: handler(a, c, body),
        )


Write = Annotated[Command, Depends()]
