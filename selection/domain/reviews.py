from typing import Annotated

from pydantic import Field

from shared.contracts import Context, Schema
from shared.errors import require
from shared.utils import now

from .state import AssignmentRecord, ReviewRecord, Snapshot
from .submissions import authors, in_review, staff


class Assignment(Schema):
    """Описывает запрос на назначение рецензента."""

    reviewerId: str


class Recusal(Assignment):
    """Описывает отвод рецензента и его причину."""

    reason: str = Field(min_length=1, max_length=500)


class Review(Schema):
    """Описывает оценки и обоснование рецензии на конкретную редакцию."""

    revisionId: str
    scores: dict[str, Annotated[int, Field(strict=True, ge=1, le=5)]]
    rationale: str = Field(min_length=1, max_length=3000)


def assigned(application: Snapshot, context: Context) -> bool:
    """Проверяет наличие действующего назначения у рецензента."""
    return staff(application, context, "reviewer") and any(
        assignment["active"] and assignment["user"] == context.user
        for assignment in application["assignments"]
    )


def assign(application: Snapshot, context: Context, data: Assignment) -> None:
    """Назначает рецензента после проверки его роли и конфликта интересов."""
    require(staff(application, context, "coordinator"))
    in_review(application)
    user = data.reviewerId
    require(
        user in context.reviewers
        and user not in authors(application)
        and user not in application["conflicts"],
        "Рецензент недоступен, указан автором или отведён",
    )
    require(
        not any(
            assignment["active"] and assignment["user"] == user
            for assignment in application["assignments"]
        ),
        "Уже назначен",
        409,
    )
    application["assignments"].append(
        AssignmentRecord(user=user, active=True, by=context.user, at=now().isoformat())
    )


def recuse(application: Snapshot, context: Context, data: Recusal) -> None:
    """Фиксирует конфликт интересов и закрывает назначение рецензента."""
    user = data.reviewerId
    require(
        staff(application, context, "coordinator")
        or (assigned(application, context) and context.user == user)
    )
    in_review(application)
    require(
        user in context.reviewers and user not in application["conflicts"],
        "Проверьте рецензента",
        409,
    )
    application["conflicts"].append(user)
    for assignment in application["assignments"]:
        if assignment["user"] == user:
            assignment["active"] = False
            assignment["reason"] = data.reason
            assignment["recusedBy"] = context.user


def review(application: Snapshot, context: Context, data: Review) -> None:
    """Сохраняет рецензию на действующую редакцию по критериям выпуска."""
    require(assigned(application, context), "Нет действующего назначения")
    in_review(application)
    require(data.revisionId == application["current"], "Версия изменилась", 412)
    require(
        set(data.scores) == set(context.criteria), "Оцените все критерии выпуска", 422
    )
    require(
        not any(
            review["user"] == context.user
            and review["revisionId"] == application["current"]
            and review["criteriaVersion"] == context.criteriaVersion
            for review in application["reviews"]
        ),
        "Рецензия уже записана",
        409,
    )
    application["reviews"].append(
        ReviewRecord(
            scores=data.scores,
            rationale=data.rationale,
            revisionId=data.revisionId,
            user=context.user,
            at=now().isoformat(),
            criteriaVersion=context.criteriaVersion,
        )
    )
