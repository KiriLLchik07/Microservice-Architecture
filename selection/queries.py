from common import Context, Json

from .reviews import assigned
from .state import Snapshot
from .submissions import current, staff


def access(a: Snapshot, c: Context) -> str | None:
    """Определяет, в каком качестве пользователь может просматривать заявку."""
    if a["owner"] == c.user and "speaker" in c.roles:
        return "owner"
    if a["status"] != "draft":
        if staff(a, c, "chair") or staff(a, c, "coordinator"):
            return "committee"
        if assigned(a, c):
            return "reviewer"
    return None


def present(a: Snapshot, c: Context, brief: bool = False) -> Json | None:
    """Формирует краткое или подробное представление заявки с учётом прав."""
    role = access(a, c)
    if not role:
        return None
    d: Json = dict(
        id=a["id"],
        version=a["version"],
        status=a["status"],
        owner=a["owner"],
        current=a["current"],
        pending=a["pending"],
        updated=a["updated"],
    )
    d.update(view=role, title=current(a)["title"] or "Без названия")
    if brief:
        return d

    def clean(content: Json) -> Json:
        """Убирает содержимое вложения и добавляет признак его наличия."""
        return {k: v for k, v in content.items() if k != "attachment"} | {
            "hasFile": bool(content["attachment"])
        }

    d.update(
        content=clean(current(a)),
        decision=a["decision"],
        revisions=[{**r, "content": clean(r["content"])} for r in a["revisions"]],
    )
    if role == "owner":
        d["messages"] = [
            {k: v for k, v in m.items() if k != "by"}
            for m in a["messages"]
            if m["audience"] == "speaker"
        ]
        if d["decision"]:
            d["decision"] = {k: v for k, v in d["decision"].items() if k != "by"}
    else:
        d.update(
            messages=a["messages"],
            assignments=a["assignments"],
            conflicts=a["conflicts"],
            reviews=a["reviews"],
            history=a["history"],
        )
    return d
