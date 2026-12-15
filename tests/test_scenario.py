"""Exercise both ASGI apps, including the HTTP contract, without sending mail."""

# ruff: noqa: E402
import os
import tempfile
from collections.abc import Iterator
from datetime import timedelta
from typing import cast
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    SELECTION_DB=f"sqlite:///{tmp.name}/selection.db",
    CORE_DB=f"sqlite:///{tmp.name}/core.db",
    SERVICE_TOKEN="test-only",
    CORE_URL="http://core",
    DEMO_PASSWORD="testing",
    WORKERS="0",
)

from core import core_api
from core.infrastructure.models import Edition, Inbox, Talk
from mailer import delivery as mailer
from platform_storage import mail_queue
from platform_storage.database import db as core_db
from platform_storage.letters import Letter
from selection import main as api
from selection.infrastructure import core_client, publisher
from selection.infrastructure.repository import Application, Outbox, Receipt, db
from shared.contracts import Json
from shared.utils import now

content = dict(
    title="Доклад",
    abstract="Тезисы",
    audience="Инженеры",
    benefit="Практика",
    format="Доклад",
    duration=30,
    language="Русский",
    committeeNotes="секрет",
    attachment="закрытый файл",
    publicDescription="Описание",
)
root = "/v1/applications"
ops = "/core/editions/siberia"


Clients = tuple[TestClient, TestClient, dict[str, str]]


@pytest.fixture(scope="module")
def clients() -> Iterator[Clients]:
    with TestClient(core_api.app) as core, TestClient(api.app) as select_api:
        tokens = {
            user_id: "Bearer "
            + core.post(
                "/core/login", json=dict(login=user_id, password="testing")
            ).json()["token"]
            for user_id in [
                "anna",
                "maria",
                "oleg",
                "lena",
                "pavel",
                "ivan",
                "max",
                "vera",
                "daria",
            ]
        }
        yield core, select_api, tokens


class Scenario:
    def __init__(self, clients: Clients) -> None:
        self.core, self.selection, self.tokens = clients
        self.id = ""
        self.version = 0

    def headers(self, user: str) -> dict[str, str]:
        return {"Authorization": self.tokens[user]}

    def read(self, user: str = "anna", code: int = 200) -> Json:
        response = self.selection.get(root + "/" + self.id, headers=self.headers(user))
        assert response.status_code == code, response.text
        return cast(Json, response.json())

    def cmd(
        self,
        action: str = "",
        user: str = "anna",
        body: Json | None = None,
        code: int = 200,
        key: str | None = None,
        version: int | None = None,
    ) -> Json:
        path = root + ("/" + self.id + "/" + action if action else "")
        response = self.selection.request(
            "PATCH" if action == "draft" else "POST",
            path,
            headers={
                **self.headers(user),
                "Idempotency-Key": key or str(uuid4()),
                "If-Match": str(self.version if version is None else version),
            },
            json=(body or {})
            if action
            else {
                "editionId": "siberia",
                "content": content if body is None else body,
            },
        )
        assert response.status_code == (201 if not action and code == 200 else code), (
            response.text
        )
        if response.is_success:
            if self.id != response.json()["id"]:
                self.version = 0
            self.id = response.json()["id"]
            self.version = max(self.version, response.json()["version"])
        return cast(Json, response.json())

    def submit(self, **changes: object) -> str:
        self.cmd(body={**content, **changes})
        self.cmd("submit")
        return str(self.read()["current"])

    def evaluate(self, user: str = "oleg") -> None:
        self.cmd("assignments", "maria", {"reviewerId": user})
        self.cmd("reviews", user, review(self.read()["current"]))

    def decide(self, result: str = "accepted", code: int = 200) -> None:
        self.cmd(
            "decisions",
            "maria",
            dict(result=result, revisionId=self.read()["current"], feedback="Спасибо"),
            code,
        )

    def admin(
        self, action: str, body: Json | None = None, code: int = 200
    ) -> Json | list[Json]:
        response = self.core.post(
            ops + "/" + action, json=body, headers=self.headers("pavel")
        )
        assert response.status_code == code, response.text
        return cast(Json | list[Json], response.json())

    def public(self) -> list[Json]:
        return list(self.core.get("/core/program/siberia").json()["talks"])

    def drain(self) -> None:
        for _ in range(10):
            publisher.publish()


@pytest.fixture()
def scenario(clients: Clients, monkeypatch: pytest.MonkeyPatch) -> Scenario:
    core, _, _ = clients

    def get_context(url: str, headers: dict[str, str], **kw: object) -> httpx.Response:
        return core.get(url.removeprefix("http://core"), headers=headers)

    monkeypatch.setattr(httpx, "get", get_context)

    def send(body: Json) -> httpx.Response:
        return core.post(
            "/internal/v1/selection-events", json=body, headers=core_client.HEADERS
        )

    monkeypatch.setattr(publisher, "send", send)
    with core_db.begin() as session:
        for model in (Letter, Inbox, Talk):
            session.execute(delete(model))
        edition = session.get(Edition, "siberia")
        assert edition is not None
        edition.deadline = now() + timedelta(days=1)
        edition.published = []
    with db.begin() as session:
        for table in (Outbox, Receipt, Application):
            session.execute(delete(table))

    return Scenario(clients)


def review(rid: str) -> Json:
    return dict(
        revisionId=rid,
        scores={"Содержание": 5, "Польза": 4, "Новизна": 5},
        rationale="Закрытая оценка",
    )


def test_draft_replay_and_withdraw(scenario: Scenario) -> None:
    scenario.cmd(body={})
    assert "title" in scenario.cmd("submit", code=422)["detail"]
    scenario.read("maria", 403)
    scenario.cmd("draft", body=content)
    first = scenario.cmd("submit", key="submit-once")
    assert scenario.cmd("submit", version=2, key="submit-once") == first
    scenario.cmd("withdraw", key="submit-once", code=409)
    scenario.cmd("withdraw", version=2, code=412)
    scenario.evaluate()
    scenario.cmd("withdraw")
    assert not scenario.read("maria")["assignments"][0]["active"]
    scenario.decide(code=409)


def test_conflicts_private_data(scenario: Scenario, clients: Clients) -> None:
    rid = scenario.submit(coauthors=["oleg"])
    scenario.read("ivan", 403)
    scenario.read("max", 403)
    assert set(scenario.read("vera")) == {"id", "status", "editionId"}
    _, selection_client, tokens = clients
    for user, status in [("anna", 200), ("oleg", 403), ("ivan", 403), ("maria", 200)]:
        response = selection_client.get(
            f"{root}/{scenario.id}/revisions/{rid}/file",
            headers={"Authorization": tokens[user]},
        )
        assert response.status_code == status
    scenario.cmd("assignments", "maria", {"reviewerId": "oleg"}, 403)
    scenario.evaluate("lena")
    scenario.cmd("recusals", "lena", {"reviewerId": "lena", "reason": "Коллега"})
    scenario.cmd("reviews", "lena", review(rid), 403)
    scenario.cmd("assignments", "maria", {"reviewerId": "lena"}, 403)
    scenario.decide(code=409)


def test_revisions(scenario: Scenario) -> None:
    rid = scenario.submit()
    scenario.evaluate()

    def revise(title: str) -> None:
        scenario.cmd(
            "revisions",
            body=dict(
                baseVersion=scenario.version, content={**content, "title": title}
            ),
        )

    revise("Версия 2")
    scenario.cmd("reviews", "oleg", review(rid), 412)
    scenario.decide(code=409)
    scenario.admin(
        "deadline",
        dict(deadline=(now() - timedelta(seconds=10)).isoformat(), reason="Проверка"),
    )
    scenario.cmd("withdraw", code=409)
    revise("Поздняя")
    assert scenario.read()["content"]["title"] == "Версия 2"
    scenario.cmd("reject", "maria")
    revise("Поздняя 2")
    scenario.cmd("approve", "maria")
    assert scenario.read()["content"]["title"] == "Поздняя 2"
    scenario.cmd("reviews", "oleg", review(scenario.read()["current"]))
    scenario.decide("rejected")
    scenario.cmd("participation", body={"result": "confirmed"}, code=409)


def test_end_to_end_and_delivery(
    scenario: Scenario, monkeypatch: pytest.MonkeyPatch, clients: Clients
) -> None:
    rid = scenario.submit()
    scenario.evaluate()
    for audience, user, msg in [
        ("internal", "oleg", "Секрет ПК"),
        ("speaker", "maria", "Вопрос"),
        ("speaker", "anna", "Ответ"),
    ]:
        scenario.cmd(
            "messages", user, dict(revisionId=rid, audience=audience, text=msg)
        )
    scenario.decide()
    owner = scenario.read()
    assert "reviews" not in owner and [
        message["text"] for message in owner["messages"]
    ] == [
        "Вопрос",
        "Ответ",
    ]
    assert owner["decision"]["feedback"] == "Спасибо"
    with db() as session:
        events = [
            outbox_entry.body
            for outbox_entry in session.scalars(
                select(Outbox)
                .where(Outbox.application == scenario.id)
                .order_by(Outbox.sequence)
            )
        ]
    assert len(events) == 3 and publisher.send(events[1]).status_code == 409
    assert "Секрет ПК" not in str(events)
    assert publisher.send(events[0]).is_success
    assert publisher.send(events[0]).json()["duplicate"]
    scenario.drain()
    slot = dict(slot=(now() + timedelta(days=20)).isoformat())
    scenario.admin("slots/" + scenario.id, slot, 409)
    scenario.cmd("participation", body={"result": "confirmed"})
    scenario.drain()
    scenario.admin("slots/" + scenario.id, slot)
    assert not scenario.public()
    public = scenario.admin("publish")
    assert isinstance(public, list)
    assert public[0]["title"] == "Доклад" and "секрет" not in str(public)
    scenario.cmd("participation", body={"result": "declined"})
    scenario.drain()
    with db() as session:
        confirmation = (
            session.scalars(
                select(Outbox).where(
                    Outbox.application == scenario.id, Outbox.sequence == 4
                )
            )
            .one()
            .body
        )
    assert publisher.send(confirmation).json()["duplicate"]
    scenario.admin("slots/" + scenario.id, slot, 409)
    assert scenario.public() == public and not scenario.admin("publish")

    def offline(_: Letter) -> None:
        raise OSError()

    monkeypatch.setattr(mailer, "send", offline)
    with core_db() as db_session:
        key = db_session.scalars(select(Letter.id)).first()
        assert key
    mailer.deliver(key)
    with core_db() as db_session:
        letter = db_session.get(Letter, key)
        assert letter is not None
        assert letter.attempts == 1
    scenario.admin("letters/" + letter.id + "/retry")
    monkeypatch.setattr(mailer, "send", lambda _: None)
    mailer.deliver(key)
    with core_db() as db_session:
        assert db_session.get_one(Letter, letter.id).sent
    assert scenario.read()["status"] == "declined"


def test_outage_and_recovery(
    scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario.submit()
    with monkeypatch.context() as mp:

        def offline(*args: object, **kwargs: object) -> None:
            raise httpx.ConnectError("offline")

        mp.setattr(httpx, "get", offline)
        scenario.cmd("withdraw", code=503)
        mp.setattr(publisher, "send", offline)
        publisher.publish()
    assert scenario.read()["status"] == "submitted"
    assert scenario.read("maria")["outbox"][0]["error"]
    with db.begin() as db_session:
        db_session.execute(update(Outbox).values(due=now()))
    publisher.publish()
    assert scenario.read("maria")["outbox"][0]["sent"]


def test_conflicted_chair_and_review_validation(scenario: Scenario) -> None:
    scenario.cmd(user="maria")
    scenario.cmd("submit", "maria")
    rid = scenario.read("maria")["current"]
    assignment = {"reviewerId": "oleg"}
    scenario.cmd("assignments", "maria", assignment, 403)
    scenario.cmd("assignments", "daria", assignment)
    for scores in [{"Польза": 4}, {**review(rid)["scores"], "Новизна": 0}]:
        scenario.cmd("reviews", "oleg", {**review(rid), "scores": scores}, 422)
    scenario.cmd("reviews", "oleg", review(rid))
    scenario.cmd("reviews", "oleg", review(rid), 409)
    decision = dict(result="accepted", revisionId=rid, feedback="Принято")
    scenario.cmd("decisions", "maria", decision, 403)
    assert "reviews" not in scenario.read("maria")
    scenario.cmd("decisions", "daria", decision)
    scenario.cmd("decisions", "daria", decision, 409)


def test_authorship_change(scenario: Scenario) -> None:
    scenario.submit()
    scenario.evaluate()
    for authors in [["oleg"], []]:
        scenario.cmd(
            "revisions",
            body=dict(
                baseVersion=scenario.version, content={**content, "coauthors": authors}
            ),
        )
        scenario.read("oleg", 403)
        scenario.cmd("assignments", "maria", {"reviewerId": "oleg"}, 403)
        scenario.decide(code=409)


def test_deadline_and_receipts(scenario: Scenario) -> None:
    scenario.cmd(body={"attachment": "я" * 33000}, code=422)
    scenario.cmd(key="one")
    scenario.cmd(body={"title": "Другая"}, key="one", code=409)
    scenario.admin(
        "deadline",
        dict(deadline=(now() - timedelta(seconds=5)).isoformat(), reason="Закрытие"),
    )
    scenario.cmd("submit", code=409)
    scenario.cmd(code=409)
    assert scenario.read()["status"] == "draft"


def test_wire_contract(scenario: Scenario, clients: Clients) -> None:
    scenario.submit()
    core, _, _ = clients
    with db() as session:
        event = session.scalars(select(Outbox)).one().body
    assert core.post("/internal/v1/selection-events", json=event).status_code == 403
    invalid_events: list[Json] = [
        {"payload": {}},
        {"payload": {**event["payload"], "committeeNotes": "Приватно"}},
        {"schemaVersion": 2},
    ]
    for extra in invalid_events:
        assert publisher.send({**event, **extra}).status_code == 422
    assert publisher.send(event).is_success
    assert (
        publisher.send({**event, "eventId": str(uuid4()), "sequence": 2}).status_code
        == 409
    )
    assert publisher.send({**event, "sequence": 5}).status_code == 409


def test_program_replacement(scenario: Scenario) -> None:
    def confirm() -> str:
        scenario.submit()
        scenario.evaluate()
        scenario.decide()
        scenario.cmd("participation", body={"result": "confirmed"})
        scenario.drain()
        return scenario.id

    first = confirm()
    start = now() + timedelta(days=10)
    slot = {"slot": start.isoformat()}
    scenario.admin("slots/" + first, slot)
    snapshot = scenario.admin("publish")
    other = confirm()
    scenario.admin(
        "slots/" + other, {"slot": (start + timedelta(minutes=29)).isoformat()}, 409
    )
    scenario.admin(
        "slots/" + other, {"slot": (start + timedelta(minutes=30)).isoformat()}
    )
    scenario.id = first
    scenario.version = scenario.read()["version"]
    scenario.cmd("participation", body={"result": "declined"})
    scenario.drain()
    scenario.admin("slots/" + other, slot)
    assert scenario.public() == snapshot
    replacement = scenario.admin("publish")
    assert isinstance(replacement, list)
    assert [talk["id"] for talk in replacement] == [other]


def test_speaker_registration_and_session(clients: Clients, scenario: Scenario) -> None:
    core, selection, _ = clients
    body = {
        "login": "New_Speaker",
        "name": "Алексей Лапин",
        "password": "demo-password",
        "editionId": "ural",
    }
    invalid_fields: list[tuple[Json, int]] = [
        ({"roles": ["chair"]}, 422),
        ({"password": "abc"}, 422),
        ({"editionId": "other"}, 404),
    ]
    for extra, code in invalid_fields:
        assert core.post("/core/register", json=body | extra).status_code == code
    registered = core.post("/core/register", json=body)
    assert registered.status_code == 201
    assert (
        core.post("/core/register", json=body | {"login": "new_speaker"}).status_code
        == 409
    )
    headers = {"Authorization": "Bearer " + registered.json()["token"]}
    assert core.get("/core/editions/ural", headers=headers).json()["roles"] == [
        "speaker"
    ]
    assert (
        core.get("/core/editions/ural/operations", headers=headers).status_code == 403
    )
    assert core.get("/core/editions/siberia", headers=headers).status_code == 403
    response = selection.post(
        root,
        json={"editionId": "ural"},
        headers={**headers, "Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201
    assert core.post("/core/logout", headers=headers).is_success
    assert core.get("/core/me", headers=headers).status_code == 401
    assert (
        core.post(
            "/core/login", json={"login": "new_speaker", "password": "wrong"}
        ).status_code
        == 401
    )
    assert core.post(
        "/core/login", json={"login": "new_speaker", "password": body["password"]}
    ).is_success


def test_queue_recovery_and_redelivery(
    scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    from redis.exceptions import ConnectionError

    ready: dict[str, float] = {}

    class Queue:
        online = False

        def zadd(self, name: str, mapping: dict[str, float], nx: bool) -> None:
            if not self.online:
                raise ConnectionError()
            assert nx and name == mail_queue.READY
            for key, score in mapping.items():
                ready.setdefault(key, score)

        def bzpopmin(self, name: str, timeout: int) -> tuple[str, str, float] | None:
            if ready:
                key = min(ready, key=ready.__getitem__)
                return (name, key, ready.pop(key))
            return None

    queue = Queue()
    monkeypatch.setattr(mail_queue, "client", lambda: queue)
    sent: list[str] = []
    monkeypatch.setattr(mailer, "send", lambda letter: sent.append(letter.id))
    scenario.submit()
    scenario.drain()
    with pytest.raises(ConnectionError):
        mail_queue.enqueue_due()
    queue.online = True
    mail_queue.enqueue_due()
    mail_queue.enqueue_due()
    assert len(ready) == 1
    key = mail_queue.pull()
    assert key and not ready
    # Worker died before SMTP and before marking sent.
    mail_queue.enqueue_due()
    assert mail_queue.pull() == key
    mailer.deliver(key)
    mailer.deliver(key)
    mail_queue.enqueue_due()
    assert not ready and sent == [key]
