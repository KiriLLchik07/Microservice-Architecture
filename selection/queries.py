from .reviews import assigned
from .submissions import current, staff


def access(a, c):
    """Определяет, в каком качестве пользователь может просматривать заявку."""
    if a["owner"] == c.user and "speaker" in c.roles:
        return "owner"
    if a["status"] != "draft":
        if staff(a, c, "chair") or staff(a, c, "coordinator"):
            return "committee"
        if assigned(a, c):
            return "reviewer"
    return None


def present(a, c, brief=False):
    """Формирует краткое или подробное представление заявки с учётом прав."""
    role = access(a, c)
    if not role:
        return None
    d = {
        k: a[k]
        for k in ("id", "version", "status", "owner", "current", "pending", "updated")
    }
    d.update(view=role, title=current(a)["title"] or "Без названия")
    if brief:
        return d

    def clean(content):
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
        for key in ("messages", "assignments", "conflicts", "reviews", "history"):
            d[key] = a[key]
    return d
