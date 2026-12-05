from tests.conftest import CLAIM


def submit(client, **overrides):
    r = client.post("/api/claims", json={**CLAIM, **overrides})
    assert r.status_code == 201, r.text
    return r.json()


def act(client, claim, action, expected=None, **body):
    return client.post(
        f"/api/claims/{claim['id']}/{action}", json={"expected_status": expected or claim["status"], **body}
    )


def ok(response):
    assert response.status_code == 200, response.text
    return response.json()


# ---------- submission & visibility ----------


def test_claimant_submits_claim(as_user):
    claim = submit(as_user("alice"))
    assert claim["status"] == "Submitted"
    assert claim["reference"].startswith("CLM-")
    assert [h["action"] for h in claim["history"]] == ["Claim submitted"]


def test_submission_validation(as_user):
    alice = as_user("alice")
    assert alice.post("/api/claims", json={**CLAIM, "incident_date": "2999-01-01"}).status_code == 422
    assert alice.post("/api/claims", json={**CLAIM, "claimed_amount": "-5"}).status_code == 422
    assert alice.post("/api/claims", json={**CLAIM, "description": "   "}).status_code == 422


def test_staff_cannot_submit_claim(as_user):
    assert as_user("sam").post("/api/claims", json=CLAIM).status_code == 403


def test_requests_without_account_are_rejected(as_user):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as anon:
        assert anon.get("/api/claims").status_code == 401


def test_claimant_only_sees_own_claims(as_user):
    alice, bob = as_user("alice"), as_user("bob")
    claim = submit(alice)
    assert bob.get(f"/api/claims/{claim['id']}").status_code == 404
    assert bob.get("/api/claims").json() == []
    assert len(alice.get("/api/claims").json()) == 1


def test_claimant_never_sees_internal_fields(as_user):
    alice, sam = as_user("alice"), as_user("sam")
    claim = submit(alice)
    claim = ok(act(sam, claim, "pickup"))
    claim = ok(act(sam, claim, "assessment", estimated_liability="2500.00", notes="Quote looks inflated"))
    assert claim["estimated_liability"] == 2500.0

    seen = ok(alice.get(f"/api/claims/{claim['id']}"))
    assert seen["estimated_liability"] is None
    assert seen["assessment_notes"] is None
    assert seen["assigned_to"] is None
    assert all(not h["internal"] for h in seen["history"])
    assert "inflated" not in str(seen)
    assert seen["status"] == "Assessment"  # status itself is always visible


# ---------- assignment ----------


def test_pickup_assigns_and_moves_to_under_review(as_user):
    claim = submit(as_user("alice"))
    sam = as_user("sam")
    claim = ok(act(sam, claim, "pickup"))
    assert claim["status"] == "Under Review"
    assert claim["assigned_to"]["full_name"] == "Sam"
    assert [c["id"] for c in sam.get("/api/claims?view=mine").json()] == [claim["id"]]
    assert sam.get("/api/claims?view=unassigned").json() == []


def test_second_pickup_conflicts(as_user):
    claim = submit(as_user("alice"))
    sam, tara = as_user("sam"), as_user("tara")
    assert act(sam, claim, "pickup").status_code == 200
    r = act(tara, claim, "pickup", expected="Under Review")
    assert r.status_code == 409
    assert "Sam" in r.json()["detail"]


def test_stale_page_conflicts(as_user):
    claim = submit(as_user("alice"))
    sam, tara = as_user("sam"), as_user("tara")
    ok(act(sam, claim, "pickup"))
    # Tara's page still shows "Submitted"
    assert act(tara, claim, "pickup", expected="Submitted").status_code == 409


def test_only_assigned_staff_can_act(as_user):
    claim = submit(as_user("alice"))
    sam, tara = as_user("sam"), as_user("tara")
    claim = ok(act(sam, claim, "pickup"))
    r = act(tara, claim, "assessment", estimated_liability="100.00")
    assert r.status_code == 403


def test_release_returns_claim_to_queue_keeping_status(as_user):
    claim = submit(as_user("alice"))
    sam, tara = as_user("sam"), as_user("tara")
    claim = ok(act(sam, claim, "pickup"))
    claim = ok(act(sam, claim, "assessment", estimated_liability="100.00"))
    claim = ok(act(sam, claim, "release"))
    assert claim["assigned_to"] is None and claim["status"] == "Assessment"
    assert [c["id"] for c in tara.get("/api/claims?view=unassigned").json()] == [claim["id"]]
    claim = ok(act(tara, claim, "pickup"))
    assert claim["status"] == "Assessment" and claim["assigned_to"]["full_name"] == "Tara"


def test_takeover_requires_reason_and_is_recorded(as_user):
    claim = submit(as_user("alice"))
    sam, tara = as_user("sam"), as_user("tara")
    claim = ok(act(sam, claim, "pickup"))
    assert act(tara, claim, "takeover").status_code == 422
    claim = ok(act(tara, claim, "takeover", reason="Sam is on leave"))
    assert claim["assigned_to"]["full_name"] == "Tara"
    last = claim["history"][-1]
    assert last["action"] == "Taken over from Sam" and last["note"] == "Sam is on leave" and last["internal"]


# ---------- lifecycle ----------


def test_full_happy_path(as_user):
    alice, sam = as_user("alice"), as_user("sam")
    claim = submit(alice)
    claim = ok(act(sam, claim, "pickup"))
    claim = ok(act(sam, claim, "information-requests", message="Please upload photos of the damage."))
    assert claim["status"] == "Information Required"

    request_id = claim["information_requests"][0]["id"]
    claim = ok(alice.get(f"/api/claims/{claim['id']}"))
    claim = ok(act(alice, claim, f"information-requests/{request_id}/response", response="Photos uploaded."))
    assert claim["status"] == "Under Review"
    assert claim["information_requests"][0]["response"] == "Photos uploaded."

    claim = ok(sam.get(f"/api/claims/{claim['id']}"))
    claim = ok(act(sam, claim, "assessment", estimated_liability="3000.00"))
    claim = ok(act(sam, claim, "decision", outcome="approve", approved_amount="2800.00"))
    assert claim["status"] == "Approved" and claim["approved_amount"] == 2800.0
    claim = ok(act(sam, claim, "settlement", payment_reference="PAY-001"))
    assert claim["status"] == "Settled"
    assert claim["settled_amount"] == 2800.0

    statuses = [h["to_status"] for h in claim["history"] if h["to_status"]]
    assert statuses == [
        "Submitted", "Under Review", "Information Required", "Under Review", "Assessment", "Approved", "Settled",
    ]


def test_early_rejection_requires_reason(as_user):
    alice, sam = as_user("alice"), as_user("sam")
    claim = ok(act(sam, submit(alice), "pickup"))
    assert act(sam, claim, "decision", outcome="reject").status_code == 422
    claim = ok(act(sam, claim, "decision", outcome="reject", reason="No incident details"))
    assert claim["status"] == "Rejected"
    assert ok(alice.get(f"/api/claims/{claim['id']}"))["rejection_reason"] == "No incident details"


def test_illegal_transitions_are_refused(as_user):
    alice, sam = as_user("alice"), as_user("sam")
    claim = ok(act(sam, submit(alice), "pickup"))
    # approve straight from Under Review (must be assessed first)
    assert act(sam, claim, "decision", outcome="approve", approved_amount="10.00").status_code == 422
    # settle a claim that isn't approved
    assert act(sam, claim, "settlement", payment_reference="PAY-1").status_code == 422
    # nothing moves once a claim is closed
    claim = ok(act(sam, claim, "decision", outcome="reject", reason="Not covered"))
    assert act(sam, claim, "assessment", estimated_liability="10.00").status_code == 422
    assert act(sam, claim, "release").status_code == 409


def test_one_open_information_request_at_a_time(as_user):
    alice, sam = as_user("alice"), as_user("sam")
    claim = ok(act(sam, submit(alice), "pickup"))
    claim = ok(act(sam, claim, "assessment", estimated_liability="10.00"))
    claim = ok(act(sam, claim, "information-requests", message="Need the police report"))
    r = act(sam, claim, "information-requests", message="And photos")
    assert r.status_code in (409, 422)


def test_claimant_cannot_respond_to_someone_elses_claim(as_user):
    alice, bob, sam = as_user("alice"), as_user("bob"), as_user("sam")
    claim = ok(act(sam, submit(alice), "pickup"))
    claim = ok(act(sam, claim, "information-requests", message="Need the police report"))
    rid = claim["information_requests"][0]["id"]
    assert act(bob, claim, f"information-requests/{rid}/response", response="hi").status_code == 404
    assert act(sam, claim, f"information-requests/{rid}/response", response="hi").status_code == 403


# ---------- documents ----------


def test_document_upload_and_access(as_user):
    alice, bob, sam = as_user("alice"), as_user("bob"), as_user("sam")
    claim = submit(alice)
    url = f"/api/claims/{claim['id']}/documents"
    r = alice.post(url, files={"file": ("photo.png", b"\x89PNG fake", "image/png")})
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]

    assert alice.post(url, files={"file": ("x.exe", b"MZ", "application/x-msdownload")}).status_code == 415
    assert sam.post(url, files={"file": ("a.txt", b"hi", "text/plain")}).status_code == 403  # not assigned

    assert alice.get(f"{url}/{doc_id}").content == b"\x89PNG fake"
    assert sam.get(f"{url}/{doc_id}").status_code == 200
    assert bob.get(f"{url}/{doc_id}").status_code == 404


def test_conditional_update_blocks_a_true_race(as_user, users):
    """Two requests both read the claim as unassigned before either writes: only one may win."""
    import uuid

    import pytest
    from fastapi import HTTPException

    from app.database import SessionLocal
    from app.models import Claim, ClaimStatus, User
    from app.workflow import apply_change

    claim_id = uuid.UUID(submit(as_user("alice"))["id"])
    with SessionLocal() as db1, SessionLocal() as db2:
        c1, c2 = db1.get(Claim, claim_id), db2.get(Claim, claim_id)  # both see Submitted, unassigned
        sam, tara = db1.get(User, uuid.UUID(users["sam"])), db2.get(User, uuid.UUID(users["tara"]))
        common = dict(expected_status=ClaimStatus.SUBMITTED, new_status=ClaimStatus.UNDER_REVIEW,
                      expected_assignee=None, action="Picked up", internal=True)

        apply_change(db1, c1, sam, values={"assigned_to_id": sam.id}, **common)
        with pytest.raises(HTTPException) as exc:
            apply_change(db2, c2, tara, values={"assigned_to_id": tara.id}, **common)
        assert exc.value.status_code == 409

    claim = as_user("sam").get(f"/api/claims/{claim_id}").json()
    assert claim["assigned_to"]["full_name"] == "Sam"
    assert sum(h["action"] == "Picked up" for h in claim["history"]) == 1
