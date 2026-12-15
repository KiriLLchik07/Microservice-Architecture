"""Populate a fresh demonstration environment without overwriting existing accounts."""

import os
from datetime import timedelta

from platform_storage.database import db
from shared.utils import now

from .authentication.passwords import password_hash
from .infrastructure.models import Account, Edition


def seed() -> None:
    """Создаёт демонстрационные выпуски и учётные записи."""
    with db.begin() as db_session:
        for key, name, days in [
            ("siberia", "Сибирь · 2027", 30),
            ("ural", "Урал · 2027", 60),
        ]:
            if db_session.get(Edition, key):
                continue
            db_session.add(
                Edition(
                    id=key,
                    name=name,
                    deadline=now() + timedelta(days=days),
                    timezone="Asia/Omsk" if key == "siberia" else "Asia/Yekaterinburg",
                    criteria=["Содержание", "Польза", "Новизна"],
                )
            )
        for user, name, roles in [
            ("anna", "Анна Лебедева", ["speaker"]),
            ("ivan", "Иван Орлов", ["speaker"]),
            ("maria", "Мария Волкова", ["coordinator", "chair", "speaker"]),
            ("daria", "Дарья Власова", ["coordinator", "chair"]),
            ("oleg", "Олег Соколов", ["reviewer", "speaker"]),
            ("lena", "Елена Миронова", ["reviewer", "speaker"]),
            ("pavel", "Павел Смирнов", ["organizer"]),
            ("vera", "Вера Белова", ["support"]),
            ("max", "Максим Котов", ["chair", "coordinator", "reviewer"]),
        ]:
            if db_session.get(Account, user):
                continue
            mapping = {"siberia": roles} if user != "max" else {"ural": roles}
            if user in ("anna", "ivan", "pavel", "oleg", "lena"):
                mapping["ural"] = roles
            db_session.add(
                Account(
                    id=user,
                    name=name,
                    roles=mapping,
                    password=password_hash(os.environ["DEMO_PASSWORD"]),
                )
            )
