# Claims Management System — prototype

Take-home assessment for the Young Graduate Program (Full-stack Developer).

One Angular app for **claimants** (report an incident, track it, answer questions, see the decision) and **claims staff** (pick up claims, assess, approve/reject, settle, see team workload and liability exposure). The FastAPI backend enforces every rule; the UI never decides permissions on its own.

**Docs:** [Workflow](docs/workflow.md) · [Architecture](docs/architecture.md) · [AI working journal](docs/ai-working-journal.md) · [Early notes](docs/journal/early-notes.md)

The AI working journal and early notes were written in Obsidian as I worked, then copied into this repo. The only change was turning Obsidian `[[links]]` in my own writing into normal links; the ones left inside quoted prompts are exactly what I typed. Early notes are my own thinking before any AI brainstorming.

## Run it

Needs Python 3.12+ and Node 20+. No database server or Docker: it uses SQLite.

```powershell
# backend (http://127.0.0.1:8000, API docs at /docs)
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
# frontend (http://localhost:4200, proxies /api to the backend)
cd frontend
npm install
npm start
```

On first start the backend creates `backend/cms.db` and seeds 3 claimants, 3 staff and 12 claims covering every status. Delete `cms.db` to reset.

**Pick an account** with the *Acting as* menu in the header. Try:

1. **Aisha Rahman** (claimant): open the *Information Required* claim and answer it.
2. **Dana Lee** (staff): open the same claim, record an assessment, approve, then mark as settled.
3. **Team overview** (staff): watch the liability and workload numbers move.
4. Open an unassigned claim as one staff member and pick it up as another in a second browser: the slower one gets a clear conflict message.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

21 API tests: full lifecycle, illegal transitions, claimant isolation, hidden internal fields, double pick-up (including a true two-session race), take-over, uploads, and dashboard figures checked against hand-computed totals.

## How it works

```
frontend/src/app/            backend/app/
  api.ts        types + HTTP    models.py      5 tables
  app.ts        shell, switcher workflow.py    transition table + conflict-safe update
  claim-list    queue / my claims routers/      auth, claims, workflow, dashboard
  claim-detail  both roles      schemas.py     validation; money in/out
  submit-claim                  seed.py        demo data
  team-overview                 deps.py        current user + role checks
```

### Claim lifecycle

| From | To | Action | Who |
|---|---|---|---|
| Submitted | Under Review | Pick up | Staff |
| Under Review | Information Required | Request info | Assigned staff |
| Under Review | Assessment | Record assessment (estimate) | Assigned staff |
| Under Review | Rejected | Early rejection (reason) | Assigned staff |
| Information Required | Under Review | Respond | Claimant (owner) |
| Assessment | Information Required | Request info | Assigned staff |
| Assessment | Approved / Rejected | Decide (amount / reason) | Assigned staff |
| Approved | Settled | Mark settled (payment ref) | Assigned staff |

Staff can also **release** a claim back to the queue or **take over** a colleague's claim with a recorded reason, so no claim gets stuck with someone who is away.

### Design decisions

- **Backend-enforced permissions.** Claimants only ever see their own claims (others return 404). Staff can read every claim but only act on claims assigned to them.
- **No lost updates.** Each action sends the status the user saw. The write is a conditional `UPDATE … WHERE status = :expected AND assigned_to = :expected`; if another person got there first, the API returns 409 and the page reloads with the current state.
- **Internal vs. claimant-visible.** Assessment notes, liability estimates and assignment changes are flagged internal and stripped from claimant responses.
- **Audit trail.** Every action writes a history row in the same transaction.
- **Money** is `Numeric(14,2)` end to end; timestamps are UTC.
- **Liability is never double counted.** Undecided claims count their estimate (or the amount claimed if not yet assessed), approved claims count their approved amount, and paid money is shown separately, not as exposure.

### Prototype shortcuts

| Shortcut | Production version |
|---|---|
| Account switcher stores the user id in a cookie: anyone can act as anyone. | Real login, server-side sessions, CSRF protection. |
| SQLite, tables created at startup. | PostgreSQL (`CMS_DATABASE_URL=postgresql+psycopg://…`) with Alembic migrations. |
| One staff member can approve any amount. | Authority limits or a second approver. |
| No notifications; claimants check the app. | Email/in-app notifications. |
| Policy number is free text. | Validate against the policy system and check coverage. |
| Files stored in `backend/storage/`. | Object storage with virus scanning. |

Out of scope: a manager role, partial settlements, appeals, claim withdrawal, real-time push.
