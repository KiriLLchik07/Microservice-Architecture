"""A1. All functions mutate a private copy under application lock."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator

from common import Context, EventKind, Json, Schema, now, require, uid

from .state import Snapshot, State, Version


class Content(Schema):
    """Описывает содержание заявки, соавторов и вложение."""

    title: str = Field(default="", max_length=180)
    abstract: str = Field(default="", max_length=6000)
    audience: str = Field(default="", max_length=800)
    benefit: str = Field(default="", max_length=1000)
    format: str = Field(default="", max_length=60)
    duration: int | None = Field(default=None, ge=5, le=180, strict=True)
    language: str = Field(default="", max_length=60)
    coauthors: list[str] = Field(default_factory=list, max_length=10)
    publicDescription: str = Field(default="", max_length=3000)
    committeeNotes: str = Field(default="", max_length=4000)
    attachment: Annotated[str, StringConstraints(strip_whitespace=False)] = Field(
        default="",
        max_length=65536,
        description="Закрытое текстовое вложение для ПК, UTF-8",
    )

    @field_validator("attachment")
    @classmethod
    def text_file(cls, value: str) -> str:
        """Проверяет размер и содержимое текстового вложения."""
        if len(value.encode()) > 65536 or "\x00" in value:
            raise ValueError("Нужен текстовый файл до 64 КиБ")
        return value


class Create(Schema):
    """Описывает запрос на создание черновика для выпуска."""

    editionId: str
    content: Content = Field(default_factory=Content)


class Revision(Schema):
    """Описывает новую редакцию и указывает версию, на которой она основана."""

    baseVersion: int
    content: Content


class Decision(Schema):
    """Описывает решение программного комитета по версии заявки."""

    revisionId: str
    result: Literal["accepted", "rejected"]
    feedback: str = Field(min_length=1, max_length=3000)


class Participation(Schema):
    """Описывает подтверждение участия или отказ спикера."""

    result: Literal["confirmed", "declined"]


def new_state(content: Json) -> State:
    """Создаёт начальное состояние заявки."""
    return State(
        status="draft",
        draft=content,
        revisions=[],
        current=None,
        pending=None,
        assignments=[],
        conflicts=[],
        reviews=[],
        messages=[],
        decision=None,
        history=[],
    )


def current(a: Snapshot) -> Json:
    """Возвращает содержание действующей редакции или черновика."""
    return next(
        (r["content"] for r in a["revisions"] if r["id"] == a["current"]), a["draft"]
    )


def authors(a: Snapshot) -> set[str]:
    # Previous authors cannot obtain committee access by editing a revision.
    """Определяет авторов по владельцу, черновику и всем редакциям заявки."""
    return {
        a["owner"],
        *a["draft"]["coauthors"],
        *(u for r in a["revisions"] for u in r["content"]["coauthors"]),
    }


def owner(a: Snapshot, c: Context) -> None:
    """Проверяет, что действие выполняет владелец заявки с ролью спикера."""
    require(c.user == a["owner"] and "speaker" in c.roles)


def staff(a: Snapshot, c: Context, role: str) -> bool:
    """Проверяет роль пользователя и отсутствие конфликта интересов."""
    return role in c.roles and c.user not in authors(a) and c.user not in a["conflicts"]


def in_review(a: Snapshot) -> None:
    """Проверяет, что заявка находится на рассмотрении."""
    require(a["status"] == "submitted", "Заявка не находится на рассмотрении", 409)


def validate(content: Json, c: Context) -> None:
    """Проверяет обязательные поля заявки и допустимость списка соавторов."""
    required = [
        "title",
        "abstract",
        "audience",
        "benefit",
        "format",
        "duration",
        "language",
    ]
    errors = {k: "Заполните поле" for k in required if not content[k]}
    co = content["coauthors"]
    if len(set(co)) != len(co) or any(u not in c.authors or u == c.user for u in co):
        errors["coauthors"] = "Выберите других авторов без повторов"
    require(not errors, errors, 422)


def add_revision(a: Snapshot, c: Context, content: Json, late: bool = False) -> None:
    """Добавляет редакцию заявки и определяет, требуется ли её согласование."""
    validate(content, c)
    rid = uid()
    a["revisions"].append(
        Version(
            id=rid,
            content=content,
            at=now().isoformat(),
            status="pending" if late else "approved",
        )
    )
    for m in a["assignments"]:
        if m["user"] in authors(a):
            m["active"] = False
    if late:
        a["pending"] = rid
    else:
        a["current"] = rid


def submit(a: Snapshot, c: Context, _: Schema) -> EventKind:
    """Подаёт черновик на рассмотрение до окончания приёма заявок."""
    owner(a, c)
    require(a["status"] == "draft", "Заявка уже подана", 409)
    require(now() < c.deadline, "Приём заявок завершён", 409)
    add_revision(a, c, a["draft"])
    a["status"] = "submitted"
    return "ApplicationSubmitted"


def edit_draft(a: Snapshot, c: Context, data: Content) -> None:
    """Обновляет переданные поля черновика."""
    owner(a, c)
    require(a["status"] == "draft", "Редактируйте через новую версию", 409)
    a["draft"].update(data.model_dump(exclude_unset=True))


def revise(a: Snapshot, c: Context, data: Revision) -> None:
    """Добавляет правку к поданной заявке и учитывает срок приёма."""
    owner(a, c)
    in_review(a)
    require(not a["pending"], "Предложение уже ожидает рассмотрения", 409)
    require(data.baseVersion == a["version"], "Обновите заявку", 412)
    add_revision(a, c, data.content.model_dump(), now() >= c.deadline)


def moderate(a: Snapshot, c: Context, action: Literal["approve", "reject"]) -> None:
    """Одобряет или отклоняет редакцию, ожидающую согласования."""
    require(staff(a, c, "chair"))
    in_review(a)
    require(a["pending"], "Нет предложенной версии", 409)
    rev = a["revisions"][-1]
    rev["status"] = "approved" if action == "approve" else "rejected"
    rev["moderator"] = c.user
    if action == "approve":
        a["current"] = a["pending"]
    a["pending"] = None


def close_assignments(a: Snapshot) -> None:
    """Закрывает назначения рецензентов по заявке."""
    for m in a["assignments"]:
        m["active"] = False


def withdraw(a: Snapshot, c: Context, _: Schema) -> EventKind:
    """Отзывает поданную заявку до дедлайна и закрывает назначения."""
    owner(a, c)
    in_review(a)
    require(now() < c.deadline, "После дедлайна обратитесь в ПК", 409)
    close_assignments(a)
    a["status"] = "withdrawn"
    return "ApplicationWithdrawn"


def decide(a: Snapshot, c: Context, data: Decision) -> EventKind:
    """Фиксирует решение комитета при наличии рецензии на актуальную редакцию."""
    require(staff(a, c, "chair"))
    in_review(a)
    require(not a["pending"], "Сначала рассмотрите правку", 409)
    require(data.revisionId == a["current"], "Версия изменилась", 412)
    eligible = (
        {x["user"] for x in a["assignments"] if x["active"]}
        - authors(a)
        - set(a["conflicts"])
    )
    require(
        any(
            r["user"] in eligible
            and r["revisionId"] == a["current"]
            and r["criteriaVersion"] == c.criteriaVersion
            for r in a["reviews"]
        ),
        "Нужна рецензия на действующую версию",
        409,
    )
    a["status"] = data.result
    a["decision"] = {**data.model_dump(), "by": c.user, "at": now().isoformat()}
    close_assignments(a)
    return "DecisionRecorded"


def participate(a: Snapshot, c: Context, data: Participation) -> EventKind:
    """Подтверждает участие спикера или фиксирует его отказ."""
    owner(a, c)
    yes = data.result == "confirmed"
    require(
        a["status"] == "accepted" or (not yes and a["status"] == "confirmed"),
        "Сейчас нельзя изменить участие",
        409,
    )
    a["status"] = data.result
    return "ParticipationConfirmed" if yes else "ParticipationDeclined"
