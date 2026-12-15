"""Read-only application views and protected files."""

from fastapi import APIRouter, Response
from sqlalchemy import select

from common import Json, require, required

from . import queries
from .core_client import context
from .repository import Application, Outbox, db, load, snapshot
from .request import Auth, item, root

router = APIRouter(tags=["Просмотр заявок"])


@router.get(root)
def listing(editionId: str, authorization: Auth) -> list[Json]:
    """Возвращает список доступных пользователю заявок выпуска."""
    c = context(editionId, authorization)
    with db() as s:
        rows = s.scalars(
            select(Application)
            .where(Application.edition == editionId)
            .order_by(Application.updated.desc())
        )
        return [v for r in rows if (v := queries.present(snapshot(r), c, True))]


@router.get(item)
def read(id: str, authorization: Auth, response: Response) -> Json:
    """Возвращает данные заявки с учётом прав пользователя."""
    with db() as s:
        row = load(s, id)
        c = context(row.edition, authorization)
        d = queries.present(snapshot(row), c)
        if "support" in c.roles and not d:
            return dict(id=id, status=row.state["status"], editionId=row.edition)
        d = required(d)
        if d["view"] == "committee":
            d["outbox"] = [
                dict(
                    type=e.body["type"], sent=e.sent, attempts=e.attempts, error=e.error
                )
                for e in s.scalars(
                    select(Outbox)
                    .where(Outbox.application == id)
                    .order_by(Outbox.sequence)
                )
            ]
        response.headers["ETag"] = f'"{row.version}"'
        return d


@router.get(item + "/revisions/{revisionId}/file")
def download(id: str, revisionId: str, authorization: Auth) -> Response:
    """Возвращает текстовое вложение указанной редакции после проверки доступа."""
    with db() as s:
        row = load(s, id)
        c = context(row.edition, authorization)
        a = snapshot(row)
        require(queries.access(a, c))
        content = next(
            (r["content"] for r in a["revisions"] if r["id"] == revisionId), None
        )
        if revisionId == "draft" and a["status"] == "draft":
            content = a["draft"]
        content = required(content, "Вложения нет", 404)
        require(content["attachment"], "Вложения нет", 404)
        return Response(
            content["attachment"],
            media_type="text/plain",
            headers={
                "Content-Disposition": "attachment; filename=committee.txt",
                "Cache-Control": "no-store",
            },
        )
