"""One locked transaction for state, command receipt and outgoing event."""

import copy
import hashlib
import json
from collections.abc import Callable

from sqlalchemy.exc import IntegrityError

from common import Context, EventKind, Json, Schema, now, require, uid

from . import publisher, queries
from . import submissions as sub
from .core_client import context
from .repository import Application, Receipt, db, load, snapshot, to_state
from .state import Snapshot


def apply(
    id: str | None,
    auth: str,
    key: str,
    match: str | None,
    action: str,
    body: Schema,
    handler: Callable[[Snapshot, Context], EventKind | None] | None,
) -> Json:
    """Выполняет команду и сохраняет изменения, результат и исходящее событие в одной транзакции."""
    data = body.model_dump(exclude_unset=action == "draft")
    fingerprint = hashlib.sha256(
        json.dumps([id, action, match, data], sort_keys=True).encode()
    ).hexdigest()

    def replay(receipt: Receipt) -> Json:
        """Проверяет совпадение повторного запроса и возвращает сохранённый результат."""
        require(
            receipt.fingerprint == fingerprint,
            "Ключ уже использован для другой команды",
            409,
        )
        return receipt.result

    with db() as s:
        edition = load(s, id).edition if id else data["editionId"]
    c = context(edition, auth)
    try:
        with db.begin() as s:
            row = load(s, id, True) if id else None
            receipt = s.get(Receipt, (c.user, key))
            if receipt:
                return replay(receipt)
            if row:
                a = snapshot(row)
                require(queries.access(a, c))
                require(
                    match in (str(row.version), f'"{row.version}"'),
                    "Заявка изменилась. Обновите данные.",
                    412,
                )
                a = copy.deepcopy(a)
                assert handler is not None
                kind = handler(a, c)
                row.state = to_state(a)
            else:
                require("speaker" in c.roles)
                require(now() < c.deadline, "Приём заявок завершён", 409)
                row = Application(
                    id=uid(),
                    edition=edition,
                    owner=c.user,
                    version=0,
                    sequence=0,
                    state=sub.new_state(data["content"]),
                )
                s.add(row)
                kind = None
            row.version += 1
            row.updated = now()
            row.state["history"].append(
                dict(
                    action=action,
                    actor=c.user,
                    version=row.version,
                    at=row.updated.isoformat(),
                    revisionId=row.state["current"],
                    reason=data.get("reason"),
                )
            )
            if kind:
                publisher.enqueue(s, row, a, kind)
            result: Json = dict(
                id=row.id, version=row.version, status=row.state["status"]
            )
            s.add(
                Receipt(actor=c.user, key=key, fingerprint=fingerprint, result=result)
            )
            return result
    except IntegrityError:
        with db() as s:
            receipt = s.get(Receipt, (c.user, key))
            if receipt:
                return replay(receipt)
        raise
