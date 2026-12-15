from typing import Annotated

from pydantic import Field

from common import Context, Schema, now, require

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


def assigned(a: Snapshot, c: Context) -> bool:
    """Проверяет наличие действующего назначения у рецензента."""
    return staff(a, c, "reviewer") and any(
        x["active"] and x["user"] == c.user for x in a["assignments"]
    )


def assign(a: Snapshot, c: Context, data: Assignment) -> None:
    """Назначает рецензента после проверки его роли и конфликта интересов."""
    require(staff(a, c, "coordinator"))
    in_review(a)
    user = data.reviewerId
    require(
        user in c.reviewers and user not in authors(a) and user not in a["conflicts"],
        "Рецензент недоступен, указан автором или отведён",
    )
    require(
        not any(x["active"] and x["user"] == user for x in a["assignments"]),
        "Уже назначен",
        409,
    )
    a["assignments"].append(
        AssignmentRecord(user=user, active=True, by=c.user, at=now().isoformat())
    )


def recuse(a: Snapshot, c: Context, data: Recusal) -> None:
    """Фиксирует конфликт интересов и закрывает назначение рецензента."""
    user = data.reviewerId
    require(staff(a, c, "coordinator") or (assigned(a, c) and c.user == user))
    in_review(a)
    require(
        user in c.reviewers and user not in a["conflicts"], "Проверьте рецензента", 409
    )
    a["conflicts"].append(user)
    for m in a["assignments"]:
        if m["user"] == user:
            m["active"] = False
            m["reason"] = data.reason
            m["recusedBy"] = c.user


def review(a: Snapshot, c: Context, data: Review) -> None:
    """Сохраняет рецензию на действующую редакцию по критериям выпуска."""
    require(assigned(a, c), "Нет действующего назначения")
    in_review(a)
    require(data.revisionId == a["current"], "Версия изменилась", 412)
    require(set(data.scores) == set(c.criteria), "Оцените все критерии выпуска", 422)
    require(
        not any(
            r["user"] == c.user
            and r["revisionId"] == a["current"]
            and r["criteriaVersion"] == c.criteriaVersion
            for r in a["reviews"]
        ),
        "Рецензия уже записана",
        409,
    )
    a["reviews"].append(
        ReviewRecord(
            scores=data.scores,
            rationale=data.rationale,
            revisionId=data.revisionId,
            user=c.user,
            at=now().isoformat(),
            criteriaVersion=c.criteriaVersion,
        )
    )
