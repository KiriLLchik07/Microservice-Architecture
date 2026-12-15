from fastapi import APIRouter, Depends

from core.authentication.dependencies import machine
from shared.contracts import Event

from .service import process_event

router = APIRouter(tags=["Выпуски и события отбора"])


@router.post("/internal/v1/selection-events", dependencies=[Depends(machine)])
def events(body: Event) -> dict[str, bool]:
    """Принимает событие сервиса заявок и обрабатывает его в транзакции."""
    return process_event(body)
