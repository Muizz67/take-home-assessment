"""Every action that changes a claim's status or owner. Rules live in app/workflow.py."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.database import utcnow
from app.deps import ClaimantUser, DbSession, StaffUser
from app.models import ClaimStatus, InformationRequest
from app.routers.claims import get_visible_claim, to_detail
from app.schemas import (
    Action,
    AssessmentIn,
    ClaimDetail,
    DecisionIn,
    InfoRequestIn,
    InfoResponseIn,
    SettlementIn,
    TakeoverIn,
)
from app.workflow import OPEN_STATUSES, apply_change, conflict, ensure_assigned_to

router = APIRouter(prefix="/claims/{claim_id}", tags=["workflow"])
S = ClaimStatus


def _money(amount) -> str:
    return f"{amount:,.2f}"


@router.post("/pickup", response_model=ClaimDetail)
def pick_up(claim_id: uuid.UUID, body: Action, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    if claim.assigned_to_id is not None:
        raise conflict(f"Already picked up by {claim.assigned_to.full_name}")
    if claim.status not in OPEN_STATUSES:
        raise conflict("This claim is closed")
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        new_status=S.UNDER_REVIEW if claim.status == S.SUBMITTED else None,  # released claims keep their status
        expected_assignee=None,
        values={"assigned_to_id": user.id},
        action="Picked up",
        internal=True,
    )
    return to_detail(claim, user)


@router.post("/release", response_model=ClaimDetail)
def release(claim_id: uuid.UUID, body: Action, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    ensure_assigned_to(claim, user)
    if claim.status not in OPEN_STATUSES:
        raise conflict("This claim is closed")
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        expected_assignee=user.id,
        values={"assigned_to_id": None},
        action="Released to queue",
        internal=True,
    )
    return to_detail(claim, user)


@router.post("/takeover", response_model=ClaimDetail)
def take_over(claim_id: uuid.UUID, body: TakeoverIn, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    if claim.status not in OPEN_STATUSES:
        raise conflict("This claim is closed")
    if claim.assigned_to_id is None:
        raise conflict("This claim is unassigned. Pick it up instead.")
    if claim.assigned_to_id == user.id:
        raise conflict("This claim is already assigned to you")
    previous = claim.assigned_to.full_name
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        expected_assignee=claim.assigned_to_id,
        values={"assigned_to_id": user.id},
        action=f"Taken over from {previous}",
        note=body.reason,
        internal=True,
    )
    return to_detail(claim, user)


@router.post("/information-requests", response_model=ClaimDetail)
def request_information(claim_id: uuid.UUID, body: InfoRequestIn, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    ensure_assigned_to(claim, user)
    if any(r.responded_at is None for r in claim.information_requests):
        raise conflict("There is already an open information request on this claim")
    db.add(InformationRequest(claim_id=claim.id, requested_by_id=user.id, message=body.message))
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        new_status=S.INFORMATION_REQUIRED,
        expected_assignee=user.id,
        action="Information requested",
        note=body.message,
    )
    return to_detail(claim, user)


@router.post("/information-requests/{request_id}/response", response_model=ClaimDetail)
def respond_to_request(
    claim_id: uuid.UUID, request_id: uuid.UUID, body: InfoResponseIn, user: ClaimantUser, db: DbSession
):
    claim = get_visible_claim(db, claim_id, user)  # 404 unless it's the claimant's own claim
    req = db.get(InformationRequest, request_id)
    if req is None or req.claim_id != claim.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Information request not found")
    if req.responded_at is not None:
        raise conflict("This request has already been answered")
    req.response = body.response
    req.responded_at = utcnow()
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        new_status=S.UNDER_REVIEW,
        action="Information provided",
        note=body.response,
    )
    return to_detail(claim, user)


@router.post("/assessment", response_model=ClaimDetail)
def record_assessment(claim_id: uuid.UUID, body: AssessmentIn, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    ensure_assigned_to(claim, user)
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        new_status=S.ASSESSMENT,
        expected_assignee=user.id,
        values={
            "estimated_liability": body.estimated_liability,
            "assessment_notes": body.notes,
            "assessed_at": utcnow(),
        },
        action="Assessment recorded",
        note=f"Estimated liability {_money(body.estimated_liability)}" + (f". {body.notes}" if body.notes else ""),
        internal=True,
    )
    return to_detail(claim, user)


@router.post("/decision", response_model=ClaimDetail)
def decide(claim_id: uuid.UUID, body: DecisionIn, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    ensure_assigned_to(claim, user)
    common = {"decided_at": utcnow(), "decided_by_id": user.id}
    if body.outcome == "approve":
        apply_change(
            db, claim, user,
            expected_status=body.expected_status,
            new_status=S.APPROVED,
            expected_assignee=user.id,
            values={**common, "approved_amount": body.approved_amount},
            action="Claim approved",
            note=f"Approved amount {_money(body.approved_amount)}",
        )
    else:
        apply_change(
            db, claim, user,
            expected_status=body.expected_status,
            new_status=S.REJECTED,
            expected_assignee=user.id,
            values={**common, "rejection_reason": body.reason},
            action="Claim rejected",
            note=body.reason,
        )
    return to_detail(claim, user)


@router.post("/settlement", response_model=ClaimDetail)
def settle(claim_id: uuid.UUID, body: SettlementIn, user: StaffUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    ensure_assigned_to(claim, user)
    apply_change(
        db, claim, user,
        expected_status=body.expected_status,
        new_status=S.SETTLED,
        expected_assignee=user.id,
        values={
            "settled_amount": claim.approved_amount,  # one settlement, equal to the approved amount
            "payment_reference": body.payment_reference,
            "settled_at": utcnow(),
        },
        action="Claim settled",
        note=f"Paid {_money(claim.approved_amount)} (ref {body.payment_reference})" if claim.approved_amount else None,
    )
    return to_detail(claim, user)
