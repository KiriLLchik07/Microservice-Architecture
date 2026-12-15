import copy
import hashlib
import json
import re
from typing import Annotated

import httpx
from fastapi import Body, Depends, Header, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from common import Context, Schema, bearer, now, require, service, uid

from . import discussions, publisher, queries, reviews
from . import submissions as sub
from .repository import Application, Base, Outbox, Receipt, db

app = service("Отбор докладов", Base, db, lambda: None, publisher.publish)
root = "/v1/applications"
item = root + "/{id}"
Auth = Annotated[str, Depends(bearer)]
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]


def context(edition, auth):
    """Получает из ядра права пользователя и условия подачи заявок на выпуск."""
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", edition), "Неверный код выпуска", 422)
    try:
        r = httpx.get(
            f"{publisher.URL}/internal/v1/editions/{edition}/selection-context",
            headers={**publisher.HEADERS, "Authorization": auth},
            timeout=2,
        )
        if r.status_code in (401, 403, 404):
            raise HTTPException(r.status_code, "Сессия истекла или выпуск недоступен")
        r.raise_for_status()
        c = Context.model_validate(r.json())
        require(c.editionId == edition, "Неверный выпуск", 503)
        return c
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Не удалось проверить права и сроки в ядре")


def load(s, id, lock=False):
    """Загружает заявку и при необходимости блокирует её строку до конца транзакции."""
    row = s.get(Application, id, with_for_update=lock)
    require(row is not None, "Заявка не найдена", 404)
    return row


def snapshot(row):
    """Собирает состояние заявки и данные её записи в один словарь."""
    return dict(
        **row.state,
        id=row.id,
        version=row.version,
        owner=row.owner,
        updated=row.updated.isoformat(),
    )


@app.get(root)
def listing(editionId: str, authorization: Auth):
    """Возвращает список доступных пользователю заявок выпуска."""
    c = context(editionId, authorization)
    with db() as s:
        rows = s.scalars(
            select(Application)
            .where(Application.edition == editionId)
            .order_by(Application.updated.desc())
        )
        return [v for r in rows if (v := queries.present(snapshot(r), c, True))]


@app.get(item)
def read(id: str, authorization: Auth, response: Response):
    """Возвращает данные заявки с учётом прав пользователя."""
    with db() as s:
        row = load(s, id)
        c = context(row.edition, authorization)
        d = queries.present(snapshot(row), c)
        if "support" in c.roles and not d:
            return dict(id=id, status=row.state["status"], editionId=row.edition)
        require(d)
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


@app.get(item + "/revisions/{revisionId}/file")
def download(id: str, revisionId: str, authorization: Auth):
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
        require(content and content["attachment"], "Вложения нет", 404)
        return Response(
            content["attachment"],
            media_type="text/plain",
            headers={
                "Content-Disposition": "attachment; filename=committee.txt",
                "Cache-Control": "no-store",
            },
        )


def apply(id, auth, key, match, action, data, handler):
    """Выполняет команду и сохраняет изменения, результат и исходящее событие в одной транзакции."""
    fingerprint = hashlib.sha256(
        json.dumps([id, action, match, data], sort_keys=True).encode()
    ).hexdigest()

    def replay(receipt):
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
                kind = handler(a, c, data)
                row.state = {k: a[k] for k in row.state}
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
            result = dict(id=row.id, version=row.version, status=row.state["status"])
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


@app.post(root, status_code=201)
def create(body: sub.Create, authorization: Auth, key: Key):
    """Создаёт черновик заявки для указанного выпуска."""
    return apply(None, authorization, key, None, "create", body.model_dump(), None)


def register(action, model, handler):
    """Регистрирует HTTP-маршрут для команды изменения заявки."""
    def command(
        id: str,
        authorization: Auth,
        key: Key,
        body: model = Body(...),
        if_match: str = Header(),
    ):
        """Проверяет тело запроса и передаёт команду на выполнение."""
        data = body.model_dump(exclude_unset=action == "draft")
        return apply(id, authorization, key, if_match, action, data, handler)

    app.add_api_route(
        item + "/" + action,
        command,
        name=action,
        methods=["PATCH" if action == "draft" else "POST"],
    )


register("draft", sub.Content, sub.edit_draft)
register("submit", Schema, sub.submit)
register("revisions", sub.Revision, sub.revise)
register("approve", Schema, lambda a, c, d: sub.moderate(a, c, "approve"))
register("reject", Schema, lambda a, c, d: sub.moderate(a, c, "reject"))
register("withdraw", Schema, sub.withdraw)
register("assignments", reviews.Assignment, reviews.assign)
register("recusals", reviews.Recusal, reviews.recuse)
register("reviews", reviews.Review, reviews.review)
register("messages", discussions.Message, discussions.post)
register("decisions", sub.Decision, sub.decide)
register("participation", sub.Participation, sub.participate)
