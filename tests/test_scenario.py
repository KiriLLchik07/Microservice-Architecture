"""Exercise both ASGI apps, including the HTTP contract, without sending mail."""

# ruff: noqa: E402
import os
import tempfile
from datetime import timedelta
from uuid import uuid4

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

from common import now
from core import core_api, mailer
from core.storage import Edition, Inbox, Letter, Talk
from core.storage import db as core_db
from selection import publisher
from selection import submission_controller as api
from selection.repository import Application, Outbox, Receipt, db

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


@pytest.fixture(scope="module")
def clients():
    with TestClient(core_api.app) as core, TestClient(api.app) as select_api:
        tokens = {
            u: "Bearer "
            + core.post("/core/login", json=dict(login=u, password="testing")).json()[
                "token"
            ]
            for u in [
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


@pytest.fixture()
def scenario(clients, monkeypatch):
    core, s, tokens = clients

    def headers(user):
        return {"Authorization": tokens[user]}

    def get_context(url, headers, **kw):
        return core.get(url.removeprefix("http://core"), headers=headers)

    monkeypatch.setattr(api.httpx, "get", get_context)

    def send(body):
        return core.post(
            "/internal/v1/selection-events", json=body, headers=publisher.HEADERS
        )

    monkeypatch.setattr(publisher, "send", send)
    with core_db.begin() as session:
        for model in (Letter, Inbox, Talk):
            session.execute(delete(model))
        edition = session.get(Edition, "siberia")
        edition.deadline = now() + timedelta(days=1)
        edition.published = []
    with db.begin() as session:
        for model in (Outbox, Receipt, Application):
            session.execute(delete(model))

    class Scenario:
        def __init__(self):
            self.id = None
            self.version = 0

        def read(self, user="anna", code=200):
            r = s.get(root + "/" + self.id, headers=headers(user))
            assert r.status_code == code, r.text
            return r.json()

        def cmd(
            self, action="", user="anna", body=None, code=200, key=None, version=None
        ):
            path = root + ("/" + self.id + "/" + action if action else "")
            r = s.request(
                "PATCH" if action == "draft" else "POST",
                path,
                headers={
                    **headers(user),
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
            assert r.status_code == (201 if not action and code == 200 else code), (
                r.text
            )
            if r.is_success:
                if self.id != r.json()["id"]:
                    self.version = 0
                self.id = r.json()["id"]
                self.version = max(self.version, r.json()["version"])
            return r.json()

        def submit(self, **changes):
            self.cmd(body={**content, **changes})
            self.cmd("submit")
            return self.read()["current"]

        def evaluate(self, user="oleg"):
            self.cmd("assignments", "maria", {"reviewerId": user})
            self.cmd("reviews", user, review(self.read()["current"]))

        def decide(self, result="accepted", code=200):
            self.cmd(
                "decisions",
                "maria",
                dict(
                    result=result, revisionId=self.read()["current"], feedback="Спасибо"
                ),
                code,
            )

        def admin(self, action, body=None, code=200):
            r = core.post(ops + "/" + action, json=body, headers=headers("pavel"))
            assert r.status_code == code, r.text
            return r.json()

        def public(self):
            return core.get("/core/program/siberia").json()["talks"]

        def drain(self):
            for _ in range(10):
                publisher.publish()

    return Scenario()


def review(rid):
    return dict(
        revisionId=rid,
        scores={"Содержание": 5, "Польза": 4, "Новизна": 5},
        rationale="Закрытая оценка",
    )


def test_draft_replay_and_withdraw(scenario):
    a = scenario
    a.cmd(body={})
    assert "title" in a.cmd("submit", code=422)["detail"]
    a.read("maria", 403)
    a.cmd("draft", body=content)
    first = a.cmd("submit", key="submit-once")
    assert a.cmd("submit", version=2, key="submit-once") == first
    a.cmd("withdraw", key="submit-once", code=409)
    a.cmd("withdraw", version=2, code=412)
    a.evaluate()
    a.cmd("withdraw")
    assert not a.read("maria")["assignments"][0]["active"]
    a.decide(code=409)


def test_conflicts_private_data(scenario, clients):
    a = scenario
    rid = a.submit(coauthors=["oleg"])
    a.read("ivan", 403)
    a.read("max", 403)
    assert set(a.read("vera")) == {"id", "status", "editionId"}
    _, s, t = clients
    for user, status in [("anna", 200), ("oleg", 403), ("ivan", 403), ("maria", 200)]:
        r = s.get(
            f"{root}/{a.id}/revisions/{rid}/file", headers={"Authorization": t[user]}
        )
        assert r.status_code == status
    a.cmd("assignments", "maria", {"reviewerId": "oleg"}, 403)
    a.evaluate("lena")
    a.cmd("recusals", "lena", {"reviewerId": "lena", "reason": "Коллега"})
    a.cmd("reviews", "lena", review(rid), 403)
    a.cmd("assignments", "maria", {"reviewerId": "lena"}, 403)
    a.decide(code=409)


def test_revisions(scenario):
    a = scenario
    rid = a.submit()
    a.evaluate()

    def revise(title):
        a.cmd(
            "revisions",
            body=dict(baseVersion=a.version, content={**content, "title": title}),
        )

    revise("Версия 2")
    a.cmd("reviews", "oleg", review(rid), 412)
    a.decide(code=409)
    a.admin(
        "deadline",
        dict(deadline=(now() - timedelta(seconds=10)).isoformat(), reason="Проверка"),
    )
    a.cmd("withdraw", code=409)
    revise("Поздняя")
    assert a.read()["content"]["title"] == "Версия 2"
    a.cmd("reject", "maria")
    revise("Поздняя 2")
    a.cmd("approve", "maria")
    assert a.read()["content"]["title"] == "Поздняя 2"
    a.cmd("reviews", "oleg", review(a.read()["current"]))
    a.decide("rejected")
    a.cmd("participation", body={"result": "confirmed"}, code=409)


def test_end_to_end_and_delivery(scenario, monkeypatch, clients):
    a = scenario
    rid = a.submit()
    a.evaluate()
    for audience, user, msg in [
        ("internal", "oleg", "Секрет ПК"),
        ("speaker", "maria", "Вопрос"),
        ("speaker", "anna", "Ответ"),
    ]:
        a.cmd("messages", user, dict(revisionId=rid, audience=audience, text=msg))
    a.decide()
    owner = a.read()
    assert "reviews" not in owner and [m["text"] for m in owner["messages"]] == [
        "Вопрос",
        "Ответ",
    ]
    assert owner["decision"]["feedback"] == "Спасибо"
    with db() as session:
        events = [
            e.body
            for e in session.scalars(
                select(Outbox)
                .where(Outbox.application == a.id)
                .order_by(Outbox.sequence)
            )
        ]
    assert len(events) == 3 and publisher.send(events[1]).status_code == 409
    assert "Секрет ПК" not in str(events)
    assert publisher.send(events[0]).is_success
    assert publisher.send(events[0]).json()["duplicate"]
    a.drain()
    slot = dict(slot=(now() + timedelta(days=20)).isoformat())
    a.admin("slots/" + a.id, slot, 409)
    a.cmd("participation", body={"result": "confirmed"})
    a.drain()
    a.admin("slots/" + a.id, slot)
    assert not a.public()
    public = a.admin("publish")
    assert public[0]["title"] == "Доклад" and "секрет" not in str(public)
    a.cmd("participation", body={"result": "declined"})
    a.drain()
    with db() as session:
        confirmation = session.scalar(
            select(Outbox).where(Outbox.application == a.id, Outbox.sequence == 4)
        ).body
    assert publisher.send(confirmation).json()["duplicate"]
    a.admin("slots/" + a.id, slot, 409)
    assert a.public() == public and not a.admin("publish")

    def offline(_):
        raise OSError()

    monkeypatch.setattr(mailer, "send", offline)
    mailer.deliver()
    with core_db() as s:
        letter = s.scalar(select(Letter).where(Letter.error.is_not(None)))
        assert letter.attempts == 1
    a.admin("letters/" + letter.id + "/retry")
    monkeypatch.setattr(mailer, "send", lambda _: None)
    mailer.deliver()
    with core_db() as s:
        assert s.get(Letter, letter.id).sent
    assert a.read()["status"] == "declined"


def test_outage_and_recovery(scenario, monkeypatch):
    a = scenario
    a.submit()
    with monkeypatch.context() as mp:

        def offline(*args, **kwargs):
            raise api.httpx.ConnectError("offline")

        mp.setattr(api.httpx, "get", offline)
        a.cmd("withdraw", code=503)
        mp.setattr(publisher, "send", offline)
        publisher.publish()
    assert a.read()["status"] == "submitted"
    assert a.read("maria")["outbox"][0]["error"]
    with db.begin() as s:
        s.execute(update(Outbox).values(due=now()))
    publisher.publish()
    assert a.read("maria")["outbox"][0]["sent"]


def test_conflicted_chair_and_review_validation(scenario):
    a = scenario
    a.cmd(user="maria")
    a.cmd("submit", "maria")
    rid = a.read("maria")["current"]
    assignment = {"reviewerId": "oleg"}
    a.cmd("assignments", "maria", assignment, 403)
    a.cmd("assignments", "daria", assignment)
    for scores in [{"Польза": 4}, {**review(rid)["scores"], "Новизна": 0}]:
        a.cmd("reviews", "oleg", {**review(rid), "scores": scores}, 422)
    a.cmd("reviews", "oleg", review(rid))
    a.cmd("reviews", "oleg", review(rid), 409)
    decision = dict(result="accepted", revisionId=rid, feedback="Принято")
    a.cmd("decisions", "maria", decision, 403)
    assert "reviews" not in a.read("maria")
    a.cmd("decisions", "daria", decision)
    a.cmd("decisions", "daria", decision, 409)


def test_authorship_change(scenario):
    a = scenario
    a.submit()
    a.evaluate()
    for authors in [["oleg"], []]:
        a.cmd(
            "revisions",
            body=dict(baseVersion=a.version, content={**content, "coauthors": authors}),
        )
        a.read("oleg", 403)
        a.cmd("assignments", "maria", {"reviewerId": "oleg"}, 403)
        a.decide(code=409)


def test_deadline_and_receipts(scenario):
    a = scenario
    a.cmd(body={"attachment": "я" * 33000}, code=422)
    a.cmd(key="one")
    a.cmd(body={"title": "Другая"}, key="one", code=409)
    a.admin(
        "deadline",
        dict(deadline=(now() - timedelta(seconds=5)).isoformat(), reason="Закрытие"),
    )
    a.cmd("submit", code=409)
    a.cmd(code=409)
    assert a.read()["status"] == "draft"


def test_wire_contract(scenario, clients):
    a = scenario
    a.submit()
    core, _, _ = clients
    with db() as session:
        event = session.scalar(select(Outbox)).body
    assert core.post("/internal/v1/selection-events", json=event).status_code == 403
    for extra in [
        {"payload": {}},
        {"payload": {**event["payload"], "committeeNotes": "Приватно"}},
        {"schemaVersion": 2},
    ]:
        assert publisher.send({**event, **extra}).status_code == 422
    assert publisher.send(event).is_success
    assert (
        publisher.send({**event, "eventId": str(uuid4()), "sequence": 2}).status_code
        == 409
    )
    assert publisher.send({**event, "sequence": 5}).status_code == 409


def test_program_replacement(scenario):
    a = scenario

    def confirm():
        a.submit()
        a.evaluate()
        a.decide()
        a.cmd("participation", body={"result": "confirmed"})
        a.drain()
        return a.id

    first = confirm()
    start = now() + timedelta(days=10)
    slot = {"slot": start.isoformat()}
    a.admin("slots/" + first, slot)
    snapshot = a.admin("publish")
    other = confirm()
    a.admin(
        "slots/" + other, {"slot": (start + timedelta(minutes=29)).isoformat()}, 409
    )
    a.admin("slots/" + other, {"slot": (start + timedelta(minutes=30)).isoformat()})
    a.id = first
    a.version = a.read()["version"]
    a.cmd("participation", body={"result": "declined"})
    a.drain()
    a.admin("slots/" + other, slot)
    assert a.public() == snapshot
    assert [t["id"] for t in a.admin("publish")] == [other]
