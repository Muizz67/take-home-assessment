"""Demo users and claims covering every status, so each page has something to show."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import utcnow
from app.models import Claim, ClaimHistory, ClaimStatus, InformationRequest, Role, User

S = ClaimStatus


def seed(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)) is not None:
        return

    def user(name: str, role: Role) -> User:
        u = User(full_name=name, email=f"{name.split()[0].lower()}@example.com", role=role)
        db.add(u)
        return u

    aisha, ben, chloe = (user(n, Role.CLAIMANT) for n in ("Aisha Rahman", "Ben Carter", "Chloe Tan"))
    dana, raj, sofia = (user(n, Role.STAFF) for n in ("Dana Lee", "Raj Kumar", "Sofia Martinez"))
    db.flush()

    now = utcnow()
    counter = iter(range(1, 100))

    def claim(claimant, kind, location, description, days_ago, amount=None, policy=None):
        submitted = now - timedelta(days=days_ago)
        c = Claim(
            reference=f"CLM-{submitted:%Y%m%d}-{next(counter):04X}",
            claimant_id=claimant.id,
            incident_type=kind,
            incident_date=(submitted - timedelta(days=2)).date(),
            incident_location=location,
            description=description,
            claimed_amount=Decimal(amount) if amount else None,
            policy_number=policy,
            status=S.SUBMITTED,
            submitted_at=submitted,
            updated_at=submitted,
        )
        db.add(c)
        db.flush()
        db.add(ClaimHistory(claim_id=c.id, actor_id=claimant.id, action="Claim submitted",
                            to_status=S.SUBMITTED, created_at=submitted))
        return c

    def step(c, actor, day, action, to=None, note=None, internal=False, **fields):
        at = c.submitted_at + timedelta(days=day)
        db.add(ClaimHistory(claim_id=c.id, actor_id=actor.id, action=action, from_status=c.status if to else None,
                            to_status=to, note=note, internal=internal, created_at=at))
        if to:
            c.status = to
        for k, v in fields.items():
            setattr(c, k, v(at) if callable(v) else v)
        c.updated_at = at
        return at

    def pick(c, staff, day):
        step(c, staff, day, "Picked up", S.UNDER_REVIEW, internal=True, assigned_to_id=staff.id)

    def assess(c, staff, day, est, notes):
        step(c, staff, day, "Assessment recorded", S.ASSESSMENT, f"Estimated liability {Decimal(est):,.2f}. {notes}",
             internal=True, estimated_liability=Decimal(est), assessment_notes=notes, assessed_at=lambda at: at)

    def approve(c, staff, day, amount):
        step(c, staff, day, "Claim approved", S.APPROVED, f"Approved amount {Decimal(amount):,.2f}",
             approved_amount=Decimal(amount), decided_by_id=staff.id, decided_at=lambda at: at)

    def reject(c, staff, day, reason):
        step(c, staff, day, "Claim rejected", S.REJECTED, reason,
             rejection_reason=reason, decided_by_id=staff.id, decided_at=lambda at: at)

    def settle(c, staff, day, ref):
        step(c, staff, day, "Claim settled", S.SETTLED, f"Paid {c.approved_amount:,.2f} (ref {ref})",
             settled_amount=c.approved_amount, payment_reference=ref, settled_at=lambda at: at)

    def ask(c, staff, day, message):
        at = step(c, staff, day, "Information requested", S.INFORMATION_REQUIRED, message)
        db.add(InformationRequest(claim_id=c.id, requested_by_id=staff.id, message=message, created_at=at))

    # --- Unassigned ---
    claim(aisha, "Motor", "Jalan Ampang, Kuala Lumpur",
          "Rear-ended at a traffic light. Bumper and tail lights damaged; other driver admitted fault.",
          1, "3200.00", "MOT-448812")
    claim(ben, "Property", "12 Orchard Lane, Penang",
          "Burst pipe in the upstairs bathroom flooded the living room ceiling and flooring.", 0.2, "12500.00")

    c = claim(aisha, "Other", "Mid Valley Megamall",
              "Laptop bag stolen from a café table. Police report filed the same afternoon.", 7, "2600.00")
    pick(c, raj, 1)
    step(c, raj, 2, "Released to queue", internal=True, assigned_to_id=None)

    # --- With staff ---
    c = claim(chloe, "Travel", "Changi Airport, Singapore",
              "Checked suitcase did not arrive on the return flight; airline confirmed it is lost.", 4, "850.00")
    pick(c, dana, 1)

    c = claim(chloe, "Property", "Block C, Mont Kiara Residences",
              "Kitchen fire from a faulty extractor hood. Cabinets and ceiling smoke damage.", 12)
    pick(c, sofia, 2)

    c = claim(ben, "Motor", "Federal Highway, Petaling Jaya",
              "Side-swiped while changing lanes. Driver's door and mirror need replacement.", 6, "5400.00", "MOT-102934")
    pick(c, raj, 1)
    assess(c, raj, 3, "4800.00", "Workshop quote verified; door panel price slightly above market.")

    # --- Awaiting claimant ---
    c = claim(aisha, "Property", "8 Jalan Tun Razak, Kuala Lumpur",
              "Storm blew in the balcony door; water damage to the floor and a sofa.", 9, "7800.00")
    pick(c, dana, 1)
    ask(c, dana, 2, "Please upload photos of the damaged floor and sofa, and a receipt or quote for the sofa.")

    # --- Approved, awaiting settlement ---
    c = claim(chloe, "Health", "Gleneagles Hospital",
              "Emergency appendectomy while visiting family. Hospital bill attached.", 15, "2300.00", "HLT-55120")
    pick(c, raj, 1)
    assess(c, raj, 3, "2300.00", "Bill matches procedure codes.")
    approve(c, raj, 5, "2100.00")

    # --- Resolved ---
    c = claim(aisha, "Motor", "Jalan Duta toll plaza",
              "Hit a pothole; front tyre and rim damaged.", 30, "4100.00", "MOT-448812")
    pick(c, dana, 1)
    assess(c, dana, 5, "4100.00", "Covered under road hazard.")
    approve(c, dana, 8, "4100.00")
    settle(c, dana, 14, "PAY-20261031-01")

    c = claim(ben, "Travel", "Bangkok, Thailand",
              "Trip cancelled because of a typhoon warning; non-refundable hotel booking.", 40, "1200.00")
    pick(c, sofia, 1)
    assess(c, sofia, 2, "1200.00", "Booking confirmation verified.")
    approve(c, sofia, 4, "1200.00")
    settle(c, sofia, 9, "PAY-20261101-07")

    c = claim(ben, "Liability", "Ben's driveway",
              "Neighbour's child fell off a bicycle on my driveway; neighbour asking for medical costs.", 20, "3000.00")
    pick(c, sofia, 1)
    assess(c, sofia, 2, "1500.00", "Policy excludes incidents with no negligence by the insured.")
    reject(c, sofia, 3, "Your policy covers liability only where you were negligent. No negligence was found.")

    c = claim(chloe, "Motor", "Unknown",
              "Scratch on the car door, not sure when it happened.", 25, "600.00")
    pick(c, dana, 1)
    reject(c, dana, 2, "Claims must name an incident date and place. Please submit a new claim if you find these details.")

    db.commit()


if __name__ == "__main__":
    from app.database import Base, SessionLocal, engine
    import app.models  # noqa: F401

    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed(session)
