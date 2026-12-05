from tests.test_claims import act, ok, submit


def test_team_overview_is_staff_only(as_user):
    assert as_user("alice").get("/api/dashboard/team").status_code == 403


def test_team_overview_figures(as_user):
    alice, sam, tara = as_user("alice"), as_user("sam"), as_user("tara")

    submit(alice, claimed_amount="1000.00")  # unassigned, unassessed -> counts claimed amount
    submit(alice, claimed_amount=None)  # unassigned, no amount -> counts 0

    assessed = ok(act(sam, submit(alice, claimed_amount="9999.00"), "pickup"))
    ok(act(sam, assessed, "assessment", estimated_liability="400.00"))  # estimate replaces claimed amount

    approved = ok(act(sam, submit(alice, claimed_amount="5000.00"), "pickup"))
    approved = ok(act(sam, approved, "assessment", estimated_liability="4500.00"))
    ok(act(sam, approved, "decision", outcome="approve", approved_amount="4200.00"))  # estimate no longer counts

    settled = ok(act(tara, submit(alice, claimed_amount="700.00"), "pickup"))
    settled = ok(act(tara, settled, "assessment", estimated_liability="700.00"))
    settled = ok(act(tara, settled, "decision", outcome="approve", approved_amount="650.00"))
    ok(act(tara, settled, "settlement", payment_reference="PAY-9"))

    rejected = ok(act(tara, submit(alice, claimed_amount="8000.00"), "pickup"))
    ok(act(tara, rejected, "decision", outcome="reject", reason="Not covered"))  # counts 0

    d = ok(sam.get("/api/dashboard/team"))
    assert d["open"] == 4
    assert d["unassigned"] == 2
    assert d["with_staff"] == 1
    assert d["awaiting_settlement"] == 1
    assert d["resolved"] == 2

    assert d["estimated_undecided"] == 1400.0  # 1000 + 0 + 400
    assert d["unassessed_count"] == 2
    assert d["approved_unpaid"] == 4200.0
    assert d["outstanding_exposure"] == 5600.0
    assert d["paid_to_date"] == 650.0

    rows = {w["staff"]["full_name"]: w for w in d["workload"]}
    assert rows["Sam"]["active"] == 2 and rows["Sam"]["resolved"] == 0
    assert rows["Tara"]["active"] == 0 and rows["Tara"]["resolved"] == 2
    assert d["avg_days_to_decision"] is not None
    assert [c["status"] for c in d["oldest_open"]][:1] == ["Submitted"]
