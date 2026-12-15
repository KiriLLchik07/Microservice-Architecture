"""FastAPI entry point. Each operation exposes a concrete validated command."""

from common import Json, Schema, service

from . import discussions, publisher, read_api, reviews
from . import submissions as sub
from .commands import apply
from .repository import Base, db
from .request import Auth, Key, Write, item, root

app = service("Отбор докладов", Base, db, lambda: None, publisher.publish)
app.include_router(read_api.router)


@app.post(root, status_code=201, tags=["Подача"])
def create(body: sub.Create, authorization: Auth, key: Key) -> Json:
    """Создаёт черновик заявки для указанного выпуска."""
    return apply(None, authorization, key, None, "create", body, None)


@app.patch(item + "/draft", tags=["Подача"])
def draft(body: sub.Content, command: Write) -> Json:
    """Изменяет переданные поля черновика."""
    return command.execute("draft", body, sub.edit_draft)


@app.post(item + "/submit", tags=["Подача"])
def submit(body: Schema, command: Write) -> Json:
    """Подаёт заполненную заявку на рассмотрение."""
    return command.execute("submit", body, sub.submit)


@app.post(item + "/revisions", tags=["Подача"])
def revisions(body: sub.Revision, command: Write) -> Json:
    """Сохраняет новую редакцию или передаёт позднюю правку на согласование."""
    return command.execute("revisions", body, sub.revise)


@app.post(item + "/approve", tags=["Работа комитета"])
def approve(body: Schema, command: Write) -> Json:
    """Согласует предложенную спикером редакцию."""
    return command.execute(
        "approve", body, lambda a, c, d: sub.moderate(a, c, "approve")
    )


@app.post(item + "/reject", tags=["Работа комитета"])
def reject(body: Schema, command: Write) -> Json:
    """Отклоняет правку и сохраняет действующую редакцию."""
    return command.execute("reject", body, lambda a, c, d: sub.moderate(a, c, "reject"))


@app.post(item + "/withdraw", tags=["Подача"])
def withdraw(body: Schema, command: Write) -> Json:
    """Отзывает заявку и закрывает назначения рецензентов."""
    return command.execute("withdraw", body, sub.withdraw)


@app.post(item + "/assignments", tags=["Работа комитета"])
def assignments(body: reviews.Assignment, command: Write) -> Json:
    """Назначает рецензента на заявку."""
    return command.execute("assignments", body, reviews.assign)


@app.post(item + "/recusals", tags=["Работа комитета"])
def recusals(body: reviews.Recusal, command: Write) -> Json:
    """Регистрирует отвод или самоотвод рецензента."""
    return command.execute("recusals", body, reviews.recuse)


@app.post(item + "/reviews", tags=["Работа комитета"])
def submit_review(body: reviews.Review, command: Write) -> Json:
    """Принимает оценку и обоснование рецензента."""
    return command.execute("reviews", body, reviews.review)


@app.post(item + "/messages", tags=["Обсуждения"])
def messages(body: discussions.Message, command: Write) -> Json:
    """Сохраняет сообщение для спикера или внутреннее обсуждение комитета."""
    return command.execute("messages", body, discussions.post)


@app.post(item + "/decisions", tags=["Работа комитета"])
def decisions(body: sub.Decision, command: Write) -> Json:
    """Фиксирует решение комитета и обратную связь для спикера."""
    return command.execute("decisions", body, sub.decide)


@app.post(item + "/participation", tags=["Подача"])
def participation(body: sub.Participation, command: Write) -> Json:
    """Записывает подтверждение участия или отказ спикера."""
    return command.execute("participation", body, sub.participate)
