from fastapi import APIRouter

from core.authentication.dependencies import Actor

from . import service

router = APIRouter(tags=["Программа и подготовка"])


@router.post("/core/editions/{editionId}/letters/{id}/retry")
def retry(editionId: str, id: str, user: Actor) -> dict[str, bool]:
    """Ставит неотправленное письмо в очередь на ближайшую попытку доставки."""
    return service.retry(editionId, id, user)
