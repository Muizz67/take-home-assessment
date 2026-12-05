"""Claim lifecycle rules. Every status or assignment change goes through `apply_change`."""

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import utcnow
from app.models import Claim, ClaimHistory, ClaimStatus, User

S = ClaimStatus

ALLOWED_TRANSITIONS: dict[ClaimStatus, frozenset[ClaimStatus]] = {
    S.SUBMITTED: frozenset({S.UNDER_REVIEW}),
    S.UNDER_REVIEW: frozenset({S.INFORMATION_REQUIRED, S.ASSESSMENT, S.REJECTED}),
    S.INFORMATION_REQUIRED: frozenset({S.UNDER_REVIEW}),
    S.ASSESSMENT: frozenset({S.INFORMATION_REQUIRED, S.APPROVED, S.REJECTED}),
    S.APPROVED: frozenset({S.SETTLED}),
    S.SETTLED: frozenset(),
    S.REJECTED: frozenset(),
}

RESOLVED_STATUSES = frozenset({S.SETTLED, S.REJECTED})
OPEN_STATUSES = frozenset(S) - RESOLVED_STATUSES
UNDECIDED_STATUSES = frozenset({S.SUBMITTED, S.UNDER_REVIEW, S.INFORMATION_REQUIRED, S.ASSESSMENT})

ANY = object()  # sentinel: don't constrain the assignee


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def ensure_assigned_to(claim: Claim, user: User) -> None:
    if claim.assigned_to_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the staff member assigned to this claim can do this")


def ensure_status(claim: Claim, expected: ClaimStatus) -> None:
    """The client tells us which status it saw; if the claim has moved on, its page is stale."""
    if claim.status != expected:
        raise conflict(f"This claim changed while you were viewing it (now '{claim.status}'). Check the latest details and try again.")


def apply_change(
    db: Session,
    claim: Claim,
    actor: User,
    *,
    expected_status: ClaimStatus,
    action: str,
    new_status: ClaimStatus | None = None,
    expected_assignee: Any = ANY,
    values: dict[str, Any] | None = None,
    note: str | None = None,
    internal: bool = False,
) -> None:
    """Apply a change with a conditional UPDATE so two concurrent actions can't both win.

    The UPDATE only matches if the claim is still in `expected_status` (and, if given, still
    has `expected_assignee`). Zero matched rows means someone else got there first -> 409.
    The history entry, plus anything the caller already `db.add`-ed, is saved in the same
    transaction, or discarded on conflict.
    """
    ensure_status(claim, expected_status)
    if new_status is not None and new_status not in ALLOWED_TRANSITIONS[expected_status]:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"A claim cannot move from '{expected_status}' to '{new_status}'",
        )

    now = utcnow()
    changes = dict(values or {}, updated_at=now)
    if new_status is not None:
        changes["status"] = new_status

    stmt = update(Claim).where(Claim.id == claim.id, Claim.status == expected_status)
    if expected_assignee is None:
        stmt = stmt.where(Claim.assigned_to_id.is_(None))
    elif isinstance(expected_assignee, uuid.UUID):
        stmt = stmt.where(Claim.assigned_to_id == expected_assignee)

    result = db.execute(stmt.values(**changes).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback()  # also expires `claim`, so the lines below read the current row
        who = f" by {claim.assigned_to.full_name}" if claim.assigned_to else ""
        raise conflict(f"Someone else updated this claim first{who}. Check the latest details and try again.")

    db.add(
        ClaimHistory(
            claim_id=claim.id,
            actor_id=actor.id,
            action=action,
            from_status=expected_status if new_status else None,
            to_status=new_status,
            note=note,
            internal=internal,
            created_at=now,
        )
    )
    db.commit()
    db.expire(claim)  # reload columns and collections changed behind the ORM's back
