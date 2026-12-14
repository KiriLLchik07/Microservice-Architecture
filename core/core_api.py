from fastapi import Depends
from pydantic import AwareDatetime, Field
from sqlalchemy import select

from common import Event, Schema, bearer, now, require, service

from . import access, crm, mailer, program
from .storage import Base, Edition, Letter, Session, db

app = service("Ядро конференции", Base, db, access.seed, mailer.deliver, prefix="/core")
actor = Depends(access.identity)


class Login(Schema):
    login: str
    password: str


class Deadline(Schema):
    deadline: AwareDatetime
    reason: str = Field(min_length=1, max_length=500)


class Slot(Schema):
    slot: AwareDatetime | None


@app.post("/core/login")
def login(body: Login):
    with db.begin() as s:
        return {"token": access.login(s, body.login, body.password)}


@app.post("/core/logout")
def logout(authorization: str = Depends(bearer), user=actor):
    with db.begin() as s:
        session = s.get(Session, access.digest(authorization[7:]), with_for_update=True)
        if session:
            s.delete(session)
        return {"ok": True}


@app.get("/core/me")
def me(user=actor):
    with db() as s:
        return dict(
            id=user.id,
            name=user.name,
            editions=[dict(id=k, name=s.get(Edition, k).name) for k in user.roles],
        )


@app.get(
    "/internal/v1/editions/{editionId}/selection-context",
    dependencies=[Depends(access.machine)],
)
@app.get("/core/editions/{editionId}")
def context(editionId: str, user=actor):
    with db() as s:
        return access.context(s, access.edition(s, editionId, user), user)


@app.post("/internal/v1/selection-events", dependencies=[Depends(access.machine)])
def events(body: Event):
    with db.begin() as s:
        return crm.consume(s, body)


@app.get("/core/program/{editionId}")
def public(editionId: str):
    with db() as s:
        e = s.get(Edition, editionId)
        require(e, "Нет выпуска", 404)
        return dict(name=e.name, timezone=e.timezone, talks=e.published)


@app.get("/core/editions/{editionId}/operations")
def operations(editionId: str, user=actor):
    with db() as s:
        e = access.edition(s, editionId, user)
        require(set(user.roles[editionId]) & {"organizer", "coordinator"})
        return dict(
            talks=[
                dict(
                    id=t.id,
                    speaker=t.speaker,
                    status=t.status,
                    history=t.history,
                    slot=t.slot,
                    public=t.public,
                )
                for t in program.plan(s, e)
            ],
            letters=[
                dict(
                    id=letter.id,
                    recipient=letter.recipient,
                    subject=letter.subject,
                    error=letter.error,
                    attempts=letter.attempts,
                    sent=letter.sent,
                )
                for letter in s.scalars(select(Letter).where(Letter.edition == e.id))
            ],
        )


@app.post("/core/editions/{editionId}/deadline")
def deadline(editionId: str, body: Deadline, user=actor):
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        e.changes = [
            *e.changes,
            dict(
                actor=user.id,
                action="deadline",
                at=now().isoformat(),
                before=e.deadline.isoformat(),
                **body.model_dump(mode="json"),
            ),
        ]
        e.deadline = body.deadline
        return {"deadline": e.deadline}


@app.post("/core/editions/{editionId}/slots/{id}")
def slots(editionId: str, id: str, body: Slot, user=actor):
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        program.schedule(
            s,
            e,
            id,
            body.slot.astimezone(access.timezone.utc).isoformat()
            if body.slot
            else None,
            user.id,
        )
        return {"ok": True}


@app.post("/core/editions/{editionId}/publish")
def publish(editionId: str, user=actor):
    with db.begin() as s:
        e = access.edition(s, editionId, user, "organizer", True)
        program.publish(s, e, user.id)
        return e.published


@app.post("/core/editions/{editionId}/letters/{id}/retry")
def retry(editionId: str, id: str, user=actor):
    with db.begin() as s:
        access.edition(s, editionId, user, "organizer")
        letter = s.get(Letter, id, with_for_update=True)
        require(letter and letter.edition == editionId)
        require(not letter.sent, "Письмо уже отправлено", 409)
        letter.due = now()
        return {"queued": True}
