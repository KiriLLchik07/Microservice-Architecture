from selection.domain.reviews import assigned
from selection.domain.state import Snapshot
from selection.domain.submissions import current, staff
from shared.contracts import Context, Json


def access(application: Snapshot, context: Context) -> str | None:
    """Определяет, в каком качестве пользователь может просматривать заявку."""
    if application["owner"] == context.user and "speaker" in context.roles:
        return "owner"
    if application["status"] != "draft":
        if staff(application, context, "chair") or staff(
            application, context, "coordinator"
        ):
            return "committee"
        if assigned(application, context):
            return "reviewer"
    return None


def present(
    application: Snapshot, context: Context, brief: bool = False
) -> Json | None:
    """Формирует краткое или подробное представление заявки с учётом прав."""
    role = access(application, context)
    if not role:
        return None
    details: Json = dict(
        id=application["id"],
        version=application["version"],
        status=application["status"],
        owner=application["owner"],
        current=application["current"],
        pending=application["pending"],
        updated=application["updated"],
    )
    details.update(view=role, title=current(application)["title"] or "Без названия")
    if brief:
        return details

    def clean(content: Json) -> Json:
        """Убирает содержимое вложения и добавляет признак его наличия."""
        return {
            field: value for field, value in content.items() if field != "attachment"
        } | {"hasFile": bool(content["attachment"])}

    details.update(
        content=clean(current(application)),
        decision=application["decision"],
        revisions=[
            {**revision, "content": clean(revision["content"])}
            for revision in application["revisions"]
        ],
    )
    if role == "owner":
        details["messages"] = [
            {field: value for field, value in message.items() if field != "by"}
            for message in application["messages"]
            if message["audience"] == "speaker"
        ]
        if details["decision"]:
            details["decision"] = {
                field: value
                for field, value in details["decision"].items()
                if field != "by"
            }
    else:
        details.update(
            messages=application["messages"],
            assignments=application["assignments"],
            conflicts=application["conflicts"],
            reviews=application["reviews"],
            history=application["history"],
        )
    return details
