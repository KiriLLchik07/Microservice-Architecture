"""One locked transaction for state, command receipt and outgoing event."""

import copy
import hashlib
import json
from collections.abc import Callable

from sqlalchemy.exc import IntegrityError

from selection.domain import submissions as sub
from selection.domain.state import Snapshot
from selection.infrastructure import publisher
from selection.infrastructure.core_client import get_context
from selection.infrastructure.repository import (
    Application,
    Receipt,
    db,
    load,
    snapshot,
    to_state,
)
from shared.contracts import Context, EventKind, Json, Schema
from shared.errors import require
from shared.utils import now, uid

from . import queries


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

    with db() as db_session:
        edition = load(db_session, id).edition if id else data["editionId"]
    context = get_context(edition, auth)
    try:
        with db.begin() as db_session:
            row = load(db_session, id, True) if id else None
            receipt = db_session.get(Receipt, (context.user, key))
            if receipt:
                return replay(receipt)
            if row:
                application = snapshot(row)
                require(queries.access(application, context))
                require(
                    match in (str(row.version), f'"{row.version}"'),
                    "Заявка изменилась. Обновите данные.",
                    412,
                )
                application = copy.deepcopy(application)
                assert handler is not None
                kind = handler(application, context)
                row.state = to_state(application)
            else:
                require("speaker" in context.roles)
                require(now() < context.deadline, "Приём заявок завершён", 409)
                row = Application(
                    id=uid(),
                    edition=edition,
                    owner=context.user,
                    version=0,
                    sequence=0,
                    state=sub.new_state(data["content"]),
                )
                db_session.add(row)
                kind = None
            row.version += 1
            row.updated = now()
            row.state["history"].append(
                dict(
                    action=action,
                    actor=context.user,
                    version=row.version,
                    at=row.updated.isoformat(),
                    revisionId=row.state["current"],
                    reason=data.get("reason"),
                )
            )
            if kind:
                publisher.enqueue(db_session, row, application, kind)
            result: Json = dict(
                id=row.id, version=row.version, status=row.state["status"]
            )
            db_session.add(
                Receipt(
                    actor=context.user, key=key, fingerprint=fingerprint, result=result
                )
            )
            return result
    except IntegrityError:
        with db() as db_session:
            receipt = db_session.get(Receipt, (context.user, key))
            if receipt:
                return replay(receipt)
        raise
