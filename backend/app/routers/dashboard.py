from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import case, func, select

from app.database import utcnow
from app.deps import DbSession, StaffUser
from app.models import Claim, ClaimStatus, Role, User
from app.schemas import OldClaim, StaffWorkload, TeamOverview, UserBrief
from app.workflow import OPEN_STATUSES, RESOLVED_STATUSES, UNDECIDED_STATUSES

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
S = ClaimStatus
CENTS = Decimal("0.01")


def _sum(db, expr, *where) -> Decimal:
    value = db.scalar(select(func.coalesce(func.sum(expr), 0)).where(*where))
    return Decimal(str(value)).quantize(CENTS)


def _avg_days(pairs) -> float | None:
    days = [(decided - submitted).total_seconds() / 86400 for submitted, decided in pairs]
    return round(sum(days) / len(days), 1) if days else None


@router.get("/team", response_model=TeamOverview)
def team_overview(_: StaffUser, db: DbSession):
    """Definitions: see 'Team Overview Page' in the Workflow doc."""
    now = utcnow()
    by_status = {s.value: 0 for s in S}
    by_status.update(dict(db.execute(select(Claim.status, func.count()).group_by(Claim.status)).all()))

    unassigned = db.scalar(
        select(func.count()).where(Claim.status.in_(OPEN_STATUSES), Claim.assigned_to_id.is_(None))
    )

    # Liability. Each claim counts in exactly one bucket, so nothing is double counted.
    estimated = _sum(db, func.coalesce(Claim.estimated_liability, Claim.claimed_amount, 0), Claim.status.in_(UNDECIDED_STATUSES))
    unassessed = db.scalar(
        select(func.count()).where(Claim.status.in_(UNDECIDED_STATUSES), Claim.estimated_liability.is_(None))
    )
    approved_unpaid = _sum(db, Claim.approved_amount, Claim.status == S.APPROVED)
    paid = _sum(db, Claim.settled_amount, Claim.status == S.SETTLED)

    # Workload per staff member, in one GROUP BY.
    active_case = case((Claim.status.in_(OPEN_STATUSES - {S.INFORMATION_REQUIRED}), 1), else_=0)
    waiting_case = case((Claim.status == S.INFORMATION_REQUIRED, 1), else_=0)
    resolved_case = case((Claim.status.in_(RESOLVED_STATUSES), 1), else_=0)
    counts = {
        staff_id: (active, waiting, resolved)
        for staff_id, active, waiting, resolved in db.execute(
            select(Claim.assigned_to_id, func.sum(active_case), func.sum(waiting_case), func.sum(resolved_case))
            .where(Claim.assigned_to_id.is_not(None))
            .group_by(Claim.assigned_to_id)
        ).all()
    }

    # Days to decision is computed in Python: date arithmetic differs between SQLite and PostgreSQL.
    decided = db.execute(
        select(Claim.decided_by_id, Claim.submitted_at, Claim.decided_at).where(Claim.decided_at.is_not(None))
    ).all()

    workload = []
    for staff in db.scalars(select(User).where(User.role == Role.STAFF).order_by(User.full_name)):
        active, waiting, resolved = counts.get(staff.id, (0, 0, 0))
        workload.append(
            StaffWorkload(
                staff=UserBrief.model_validate(staff),
                active=active or 0,
                awaiting_claimant=waiting or 0,
                resolved=resolved or 0,
                avg_days_to_decision=_avg_days((s, d) for who, s, d in decided if who == staff.id),
            )
        )

    oldest = db.scalars(
        select(Claim).where(Claim.status.in_(OPEN_STATUSES)).order_by(Claim.submitted_at).limit(5)
    ).all()

    return TeamOverview(
        as_of=now,
        open=sum(by_status[s] for s in OPEN_STATUSES),
        unassigned=unassigned,
        with_staff=by_status[S.UNDER_REVIEW] + by_status[S.ASSESSMENT],
        awaiting_claimant=by_status[S.INFORMATION_REQUIRED],
        awaiting_settlement=by_status[S.APPROVED],
        resolved=sum(by_status[s] for s in RESOLVED_STATUSES),
        by_status=by_status,
        avg_days_to_decision=_avg_days((s, d) for _, s, d in decided),
        estimated_undecided=estimated,
        unassessed_count=unassessed,
        approved_unpaid=approved_unpaid,
        outstanding_exposure=estimated + approved_unpaid,
        paid_to_date=paid,
        workload=workload,
        oldest_open=[
            OldClaim(
                id=c.id,
                reference=c.reference,
                status=c.status,
                assigned_to=c.assigned_to.full_name if c.assigned_to else None,
                age_days=(now - c.submitted_at).days,
            )
            for c in oldest
        ],
    )
