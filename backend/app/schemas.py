import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator

from app.models import ClaimStatus, IncidentType

# Money arrives as a 2-dp decimal and leaves as a JSON number for the UI.
MoneyIn = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
MoneyOut = Annotated[Decimal, PlainSerializer(float, return_type=float)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- users ----------


class UserOut(ORM):
    id: uuid.UUID
    email: str
    full_name: str
    role: str


class UserBrief(ORM):
    id: uuid.UUID
    full_name: str


class SwitchIn(BaseModel):
    user_id: uuid.UUID


# ---------- claim input ----------


class ClaimCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident_type: IncidentType
    incident_date: date
    incident_location: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=10, max_length=5000)
    policy_number: str | None = Field(default=None, max_length=50)
    claimed_amount: MoneyIn | None = None

    @field_validator("incident_date")
    @classmethod
    def not_in_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Incident date cannot be in the future")
        return v

    @field_validator("policy_number")
    @classmethod
    def blank_to_none(cls, v: str | None) -> str | None:
        return v or None


class Action(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    expected_status: ClaimStatus  # the status the user saw; used to detect stale pages


class TakeoverIn(Action):
    reason: str = Field(min_length=3, max_length=1000)


class InfoRequestIn(Action):
    message: str = Field(min_length=5, max_length=2000)


class InfoResponseIn(Action):
    response: str = Field(min_length=2, max_length=5000)


class AssessmentIn(Action):
    estimated_liability: MoneyIn
    notes: str | None = Field(default=None, max_length=5000)


class DecisionIn(Action):
    outcome: Literal["approve", "reject"]
    approved_amount: MoneyIn | None = None
    reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def check_fields(self):
        if self.outcome == "approve" and self.approved_amount is None:
            raise ValueError("Approved amount is required to approve a claim")
        if self.outcome == "reject" and not (self.reason and self.reason.strip()):
            raise ValueError("A reason is required to reject a claim")
        return self


class SettlementIn(Action):
    payment_reference: str = Field(min_length=3, max_length=100)


# ---------- claim output ----------


class ClaimSummary(ORM):
    id: uuid.UUID
    reference: str
    status: ClaimStatus
    incident_type: str
    incident_date: date
    claimed_amount: MoneyOut | None
    submitted_at: datetime
    updated_at: datetime
    claimant: UserBrief
    assigned_to: UserBrief | None = None


class HistoryOut(ORM):
    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str | None
    note: str | None
    internal: bool
    created_at: datetime
    actor: UserBrief


class InfoRequestOut(ORM):
    id: uuid.UUID
    message: str
    response: str | None
    created_at: datetime
    responded_at: datetime | None
    requested_by: UserBrief


class DocumentOut(ORM):
    id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
    uploaded_by: UserBrief


class ClaimDetail(ClaimSummary):
    incident_location: str
    description: str
    policy_number: str | None
    approved_amount: MoneyOut | None
    rejection_reason: str | None
    decided_at: datetime | None
    payment_reference: str | None
    settled_amount: MoneyOut | None
    settled_at: datetime | None
    history: list[HistoryOut]
    information_requests: list[InfoRequestOut]
    documents: list[DocumentOut]

    # Internal: only populated for staff
    estimated_liability: MoneyOut | None = None
    assessment_notes: str | None = None
    assessed_at: datetime | None = None
    decided_by: UserBrief | None = None


# ---------- dashboard ----------


class StaffWorkload(BaseModel):
    staff: UserBrief
    active: int
    awaiting_claimant: int
    resolved: int
    avg_days_to_decision: float | None


class OldClaim(BaseModel):
    id: uuid.UUID
    reference: str
    status: str
    assigned_to: str | None
    age_days: int


class TeamOverview(BaseModel):
    as_of: datetime
    open: int
    unassigned: int
    with_staff: int
    awaiting_claimant: int
    awaiting_settlement: int
    resolved: int
    by_status: dict[str, int]
    avg_days_to_decision: float | None
    estimated_undecided: MoneyOut
    unassessed_count: int
    approved_unpaid: MoneyOut
    outstanding_exposure: MoneyOut
    paid_to_date: MoneyOut
    workload: list[StaffWorkload]
    oldest_open: list[OldClaim]
