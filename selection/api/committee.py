from fastapi import APIRouter

from selection.domain import reviews
from selection.domain import submissions as sub
from shared.contracts import Json, Schema

from .request import Write, item

router = APIRouter()


@router.post(item + "/approve", tags=["Работа комитета"])
def approve(body: Schema, command: Write) -> Json:
    """Согласует предложенную спикером редакцию."""
    return command.execute(
        "approve",
        body,
        lambda application, context, _body: sub.moderate(
            application, context, "approve"
        ),
    )


@router.post(item + "/reject", tags=["Работа комитета"])
def reject(body: Schema, command: Write) -> Json:
    """Отклоняет правку и сохраняет действующую редакцию."""
    return command.execute(
        "reject",
        body,
        lambda application, context, _body: sub.moderate(
            application, context, "reject"
        ),
    )


@router.post(item + "/assignments", tags=["Работа комитета"])
def assignments(body: reviews.Assignment, command: Write) -> Json:
    """Назначает рецензента на заявку."""
    return command.execute("assignments", body, reviews.assign)


@router.post(item + "/recusals", tags=["Работа комитета"])
def recusals(body: reviews.Recusal, command: Write) -> Json:
    """Регистрирует отвод или самоотвод рецензента."""
    return command.execute("recusals", body, reviews.recuse)


@router.post(item + "/reviews", tags=["Работа комитета"])
def submit_review(body: reviews.Review, command: Write) -> Json:
    """Принимает оценку и обоснование рецензента."""
    return command.execute("reviews", body, reviews.review)


@router.post(item + "/decisions", tags=["Работа комитета"])
def decisions(body: sub.Decision, command: Write) -> Json:
    """Фиксирует решение комитета и обратную связь для спикера."""
    return command.execute("decisions", body, sub.decide)
