"""Shapes of the JSON aggregate and the metadata supplied by the repository."""

from typing import Literal, NotRequired, TypedDict

from common import Json


class Version(TypedDict):
    id: str
    content: Json
    at: str
    status: Literal["pending", "approved", "rejected"]
    moderator: NotRequired[str]


class AssignmentRecord(TypedDict):
    user: str
    active: bool
    by: str
    at: str
    reason: NotRequired[str]
    recusedBy: NotRequired[str]


class ReviewRecord(TypedDict):
    user: str
    at: str
    criteriaVersion: int
    scores: dict[str, int]
    revisionId: str
    rationale: str


class MessageRecord(TypedDict):
    by: str
    at: str
    fromSpeaker: bool
    audience: Literal["internal", "speaker"]
    revisionId: str
    text: str


class State(TypedDict):
    status: Literal[
        "draft",
        "submitted",
        "withdrawn",
        "accepted",
        "rejected",
        "confirmed",
        "declined",
    ]
    draft: Json
    revisions: list[Version]
    current: str | None
    pending: str | None
    assignments: list[AssignmentRecord]
    conflicts: list[str]
    reviews: list[ReviewRecord]
    messages: list[MessageRecord]
    decision: Json | None
    history: list[Json]


class Snapshot(State):
    id: str
    version: int
    owner: str
    updated: str
