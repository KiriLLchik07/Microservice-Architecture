from fastapi import APIRouter

from selection.application.commands import apply
from selection.domain import submissions as sub
from shared.contracts import Json, Schema

from .request import Auth, Key, Write, item, root

router = APIRouter()


@router.post(root, status_code=201, tags=["Подача"])
def create(body: sub.Create, authorization: Auth, key: Key) -> Json:
    """Создаёт черновик заявки для указанного выпуска."""
    return apply(None, authorization, key, None, "create", body, None)


@router.patch(item + "/draft", tags=["Подача"])
def draft(body: sub.Content, command: Write) -> Json:
    """Изменяет переданные поля черновика."""
    return command.execute("draft", body, sub.edit_draft)


@router.post(item + "/submit", tags=["Подача"])
def submit(body: Schema, command: Write) -> Json:
    """Подаёт заполненную заявку на рассмотрение."""
    return command.execute("submit", body, sub.submit)


@router.post(item + "/revisions", tags=["Подача"])
def revisions(body: sub.Revision, command: Write) -> Json:
    """Сохраняет новую редакцию или передаёт позднюю правку на согласование."""
    return command.execute("revisions", body, sub.revise)


@router.post(item + "/withdraw", tags=["Подача"])
def withdraw(body: Schema, command: Write) -> Json:
    """Отзывает заявку и закрывает назначения рецензентов."""
    return command.execute("withdraw", body, sub.withdraw)


@router.post(item + "/participation", tags=["Подача"])
def participation(body: sub.Participation, command: Write) -> Json:
    """Записывает подтверждение участия или отказ спикера."""
    return command.execute("participation", body, sub.participate)
