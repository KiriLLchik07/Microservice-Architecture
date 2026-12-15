"""Форматы обмена между ядром и сервисом отбора."""

from typing import Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
)

Json = dict[str, Any]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Context(Schema):
    editionId: str
    user: str
    name: str
    roles: list[str]
    deadline: AwareDatetime
    timezone: str
    criteria: list[str]
    criteriaVersion: int
    reviewers: dict[str, str]
    authors: dict[str, str]


class Payload(Schema):
    owner: str = Field(min_length=1)
    revisionId: str = Field(min_length=1)


class DecisionPayload(Payload):
    result: Literal["accepted", "rejected"]


class ConfirmationPayload(Payload):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(max_length=3000)
    authors: list[str] = Field(min_length=1, max_length=11)
    duration: int | None = Field(default=None, ge=5, le=180)


EventKind = Literal[
    "ApplicationSubmitted",
    "ApplicationWithdrawn",
    "DecisionRecorded",
    "SpeakerQuestionPosted",
    "ParticipationConfirmed",
    "ParticipationDeclined",
]


class Event(Schema):
    eventId: str
    type: EventKind
    schemaVersion: Literal[1] = 1
    applicationId: str
    editionId: str
    sequence: int = Field(gt=0)
    occurredAt: AwareDatetime
    payload: Json

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, payload: Json, info: ValidationInfo) -> Json:
        models: dict[str, type[Payload]] = {
            "DecisionRecorded": DecisionPayload,
            "ParticipationConfirmed": ConfirmationPayload,
        }
        model = models.get(info.data.get("type", ""), Payload)
        validated_payload = model.model_validate(payload)
        if isinstance(validated_payload, ConfirmationPayload) and (
            validated_payload.authors[0] != validated_payload.owner
            or len(set(validated_payload.authors)) != len(validated_payload.authors)
        ):
            raise ValueError("Проверьте авторов")
        return validated_payload.model_dump(exclude_none=True)
