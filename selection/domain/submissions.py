"""A1. All functions mutate a private copy under application lock."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator

from shared.contracts import Context, EventKind, Json, Schema
from shared.errors import require
from shared.utils import now, uid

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


def current(application: Snapshot) -> Json:
    """Возвращает содержание действующей редакции или черновика."""
    return next(
        (
            revision["content"]
            for revision in application["revisions"]
            if revision["id"] == application["current"]
        ),
        application["draft"],
    )


def authors(application: Snapshot) -> set[str]:
    # Previous authors cannot obtain committee access by editing a revision.
    """Определяет авторов по владельцу, черновику и всем редакциям заявки."""
    return {
        application["owner"],
        *application["draft"]["coauthors"],
        *(
            user_id
            for revision in application["revisions"]
            for user_id in revision["content"]["coauthors"]
        ),
    }


def owner(application: Snapshot, context: Context) -> None:
    """Проверяет, что действие выполняет владелец заявки с ролью спикера."""
    require(context.user == application["owner"] and "speaker" in context.roles)


def staff(application: Snapshot, context: Context, role: str) -> bool:
    """Проверяет роль пользователя и отсутствие конфликта интересов."""
    return (
        role in context.roles
        and context.user not in authors(application)
        and context.user not in application["conflicts"]
    )


def in_review(application: Snapshot) -> None:
    """Проверяет, что заявка находится на рассмотрении."""
    require(
        application["status"] == "submitted", "Заявка не находится на рассмотрении", 409
    )


def validate(content: Json, context: Context) -> None:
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
    errors = {field: "Заполните поле" for field in required if not content[field]}
    co = content["coauthors"]
    if len(set(co)) != len(co) or any(
        user_id not in context.authors or user_id == context.user for user_id in co
    ):
        errors["coauthors"] = "Выберите других авторов без повторов"
    require(not errors, errors, 422)


def add_revision(
    application: Snapshot, context: Context, content: Json, late: bool = False
) -> None:
    """Добавляет редакцию заявки и определяет, требуется ли её согласование."""
    validate(content, context)
    rid = uid()
    application["revisions"].append(
        Version(
            id=rid,
            content=content,
            at=now().isoformat(),
            status="pending" if late else "approved",
        )
    )
    for assignment in application["assignments"]:
        if assignment["user"] in authors(application):
            assignment["active"] = False
    if late:
        application["pending"] = rid
    else:
        application["current"] = rid


def submit(application: Snapshot, context: Context, _: Schema) -> EventKind:
    """Подаёт черновик на рассмотрение до окончания приёма заявок."""
    owner(application, context)
    require(application["status"] == "draft", "Заявка уже подана", 409)
    require(now() < context.deadline, "Приём заявок завершён", 409)
    add_revision(application, context, application["draft"])
    application["status"] = "submitted"
    return "ApplicationSubmitted"


def edit_draft(application: Snapshot, context: Context, data: Content) -> None:
    """Обновляет переданные поля черновика."""
    owner(application, context)
    require(application["status"] == "draft", "Редактируйте через новую версию", 409)
    application["draft"].update(data.model_dump(exclude_unset=True))


def revise(application: Snapshot, context: Context, data: Revision) -> None:
    """Добавляет правку к поданной заявке и учитывает срок приёма."""
    owner(application, context)
    in_review(application)
    require(not application["pending"], "Предложение уже ожидает рассмотрения", 409)
    require(data.baseVersion == application["version"], "Обновите заявку", 412)
    add_revision(
        application, context, data.content.model_dump(), now() >= context.deadline
    )


def moderate(
    application: Snapshot, context: Context, action: Literal["approve", "reject"]
) -> None:
    """Одобряет или отклоняет редакцию, ожидающую согласования."""
    require(staff(application, context, "chair"))
    in_review(application)
    require(application["pending"], "Нет предложенной версии", 409)
    rev = application["revisions"][-1]
    rev["status"] = "approved" if action == "approve" else "rejected"
    rev["moderator"] = context.user
    if action == "approve":
        application["current"] = application["pending"]
    application["pending"] = None


def close_assignments(application: Snapshot) -> None:
    """Закрывает назначения рецензентов по заявке."""
    for assignment in application["assignments"]:
        assignment["active"] = False


def withdraw(application: Snapshot, context: Context, _: Schema) -> EventKind:
    """Отзывает поданную заявку до дедлайна и закрывает назначения."""
    owner(application, context)
    in_review(application)
    require(now() < context.deadline, "После дедлайна обратитесь в ПК", 409)
    close_assignments(application)
    application["status"] = "withdrawn"
    return "ApplicationWithdrawn"


def decide(application: Snapshot, context: Context, data: Decision) -> EventKind:
    """Фиксирует решение комитета при наличии рецензии на актуальную редакцию."""
    require(staff(application, context, "chair"))
    in_review(application)
    require(not application["pending"], "Сначала рассмотрите правку", 409)
    require(data.revisionId == application["current"], "Версия изменилась", 412)
    eligible = (
        {
            assignment["user"]
            for assignment in application["assignments"]
            if assignment["active"]
        }
        - authors(application)
        - set(application["conflicts"])
    )
    require(
        any(
            review["user"] in eligible
            and review["revisionId"] == application["current"]
            and review["criteriaVersion"] == context.criteriaVersion
            for review in application["reviews"]
        ),
        "Нужна рецензия на действующую версию",
        409,
    )
    application["status"] = data.result
    application["decision"] = {
        **data.model_dump(),
        "by": context.user,
        "at": now().isoformat(),
    }
    close_assignments(application)
    return "DecisionRecorded"


def participate(
    application: Snapshot, context: Context, data: Participation
) -> EventKind:
    """Подтверждает участие спикера или фиксирует его отказ."""
    owner(application, context)
    yes = data.result == "confirmed"
    require(
        application["status"] == "accepted"
        or (not yes and application["status"] == "confirmed"),
        "Сейчас нельзя изменить участие",
        409,
    )
    application["status"] = data.result
    return "ParticipationConfirmed" if yes else "ParticipationDeclined"
