from fastapi import APIRouter, Response

from selection.application import reading
from shared.contracts import Json

from .request import Auth, item, root

router = APIRouter(tags=["Просмотр заявок"])


@router.get(root)
def listing(editionId: str, authorization: Auth) -> list[Json]:
    """Возвращает список доступных пользователю заявок выпуска."""
    return reading.listing(editionId, authorization)


@router.get(item)
def read(id: str, authorization: Auth, response: Response) -> Json:
    """Возвращает данные заявки с учётом прав пользователя."""
    details = reading.read(id, authorization)
    if "version" in details:
        response.headers["ETag"] = f'"{details["version"]}"'
    return details


@router.get(item + "/revisions/{revisionId}/file")
def download(id: str, revisionId: str, authorization: Auth) -> Response:
    """Возвращает текстовое вложение указанной редакции после проверки доступа."""
    return Response(
        reading.download(id, revisionId, authorization),
        media_type="text/plain",
        headers={
            "Content-Disposition": "attachment; filename=committee.txt",
            "Cache-Control": "no-store",
        },
    )
