from typing import TypeVar


class DomainError(Exception):
    """Отказ в выполнении операции с понятной пользователю причиной."""

    def __init__(self, status: int, detail: object) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


ValueT = TypeVar("ValueT")


def require(
    condition: object, detail: object = "Нет доступа", status: int = 403
) -> None:
    if not condition:
        raise DomainError(status, detail)


def required(
    value: ValueT | None, detail: str = "Нет доступа", status: int = 403
) -> ValueT:
    if value is None:
        raise DomainError(status, detail)
    return value
