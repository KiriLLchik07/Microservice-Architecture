from selection.infrastructure.core_client import get_context
from selection.infrastructure.repository import (
    db,
    list_for_edition,
    load,
    outgoing_events,
    snapshot,
)
from shared.contracts import Json
from shared.errors import require, required

from . import queries


def listing(editionId: str, authorization: str) -> list[Json]:
    """Возвращает список доступных пользователю заявок выпуска."""
    context = get_context(editionId, authorization)
    with db() as db_session:
        rows = list_for_edition(db_session, editionId)
        return [
            summary
            for row in rows
            if (summary := queries.present(snapshot(row), context, True))
        ]


def read(id: str, authorization: str) -> Json:
    """Возвращает данные заявки с учётом прав пользователя."""
    with db() as db_session:
        row = load(db_session, id)
        context = get_context(row.edition, authorization)
        details = queries.present(snapshot(row), context)
        if "support" in context.roles and not details:
            return dict(id=id, status=row.state["status"], editionId=row.edition)
        details = required(details)
        if details["view"] == "committee":
            details["outbox"] = [
                dict(
                    type=outbox_entry.body["type"],
                    sent=outbox_entry.sent,
                    attempts=outbox_entry.attempts,
                    error=outbox_entry.error,
                )
                for outbox_entry in outgoing_events(db_session, id)
            ]
        return details


def download(id: str, revisionId: str, authorization: str) -> str:
    """Возвращает текстовое вложение указанной редакции после проверки доступа."""
    with db() as db_session:
        row = load(db_session, id)
        context = get_context(row.edition, authorization)
        application = snapshot(row)
        require(queries.access(application, context))
        content = next(
            (
                revision["content"]
                for revision in application["revisions"]
                if revision["id"] == revisionId
            ),
            None,
        )
        if revisionId == "draft" and application["status"] == "draft":
            content = application["draft"]
        content = required(content, "Вложения нет", 404)
        require(content["attachment"], "Вложения нет", 404)

        return str(content["attachment"])
