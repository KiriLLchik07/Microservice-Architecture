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
    return apply(None, authorization, key, None, "create", body, None)


@app.patch(item + "/draft", tags=["Подача"])
def draft(body: sub.Content, command: Write) -> Json:
    return command.execute("draft", body, sub.edit_draft)


@app.post(item + "/submit", tags=["Подача"])
def submit(body: Schema, command: Write) -> Json:
    return command.execute("submit", body, sub.submit)


@app.post(item + "/revisions", tags=["Подача"])
def revisions(body: sub.Revision, command: Write) -> Json:
    return command.execute("revisions", body, sub.revise)


@app.post(item + "/approve", tags=["Работа комитета"])
def approve(body: Schema, command: Write) -> Json:
    return command.execute(
        "approve", body, lambda a, c, d: sub.moderate(a, c, "approve")
    )


@app.post(item + "/reject", tags=["Работа комитета"])
def reject(body: Schema, command: Write) -> Json:
    return command.execute("reject", body, lambda a, c, d: sub.moderate(a, c, "reject"))


@app.post(item + "/withdraw", tags=["Подача"])
def withdraw(body: Schema, command: Write) -> Json:
    return command.execute("withdraw", body, sub.withdraw)


@app.post(item + "/assignments", tags=["Работа комитета"])
def assignments(body: reviews.Assignment, command: Write) -> Json:
    return command.execute("assignments", body, reviews.assign)


@app.post(item + "/recusals", tags=["Работа комитета"])
def recusals(body: reviews.Recusal, command: Write) -> Json:
    return command.execute("recusals", body, reviews.recuse)


@app.post(item + "/reviews", tags=["Работа комитета"])
def submit_review(body: reviews.Review, command: Write) -> Json:
    return command.execute("reviews", body, reviews.review)


@app.post(item + "/messages", tags=["Обсуждения"])
def messages(body: discussions.Message, command: Write) -> Json:
    return command.execute("messages", body, discussions.post)


@app.post(item + "/decisions", tags=["Работа комитета"])
def decisions(body: sub.Decision, command: Write) -> Json:
    return command.execute("decisions", body, sub.decide)


@app.post(item + "/participation", tags=["Подача"])
def participation(body: sub.Participation, command: Write) -> Json:
    return command.execute("participation", body, sub.participate)
