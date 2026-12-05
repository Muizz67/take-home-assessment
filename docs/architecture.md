## 1. Architecture Overview

The Claims Management System is a **prototype** built as a **modular monolith**: one Angular application, one FastAPI backend and one SQLite database.

Both user roles — Claimant and Claims Staff — use the same Angular application. The backend enforces role-based access control (RBAC) on every request.

> **Time budget:** ~5 hours. Anything that doesn't serve the brief is cut and listed in §12.

### Architecture Principles

- **Centralized data:** All records live in one database, accessed only through the backend.
    
- **Backend-enforced permissions:** Angular route guards are for navigation only; the API checks every role and ownership rule.
    
- **Explicit state machine:** Claim status changes only through a fixed transition table.
    
- **Auditability:** Every action writes a claim history entry.
    
- **Simplicity:** No infrastructure that the prototype doesn't need.
    

---

## 2. High-Level Architecture

```
flowchart TB
    subgraph Frontend["Angular Application"]
        C["Claimant pages"]
        S["Claims Staff pages"]
        SW["Header account switcher"]
    end

    API["REST API — JSON (/api, proxied in dev)"]

    subgraph Backend["FastAPI"]
        AUTH["auth — demo identity & role checks"]
        CLAIMS["claims — submit, list, detail, documents"]
        WF["workflow — pick up, release, take over, request info, respond, assess, decide, settle"]
        DASH["dashboard — team overview"]
    end

    DB[("SQLite (cms.db)")]
    FILES[("Local folder: backend/storage/")]

    C --> API
    S --> API
    SW --> API
    API --> AUTH
    API --> CLAIMS
    API --> WF
    API --> DASH
    CLAIMS --> DB
    WF --> DB
    DASH --> DB
    CLAIMS --> FILES
```

### Request Flow

1. Angular sends a request to `/api/...`. In development the Angular dev server proxies it to FastAPI, so the browser treats them as one origin (no CORS setup needed).
    
2. FastAPI reads the `cms_user` cookie to identify the user and checks their role.
    
3. The router calls the workflow/business logic, which checks claim ownership/assignment and the allowed status transition.
    
4. Changes are saved in one transaction, together with the history entry.
    
5. The backend returns JSON. Internal fields are removed for claimants.
    

---

## 3. Technology Stack

|Layer|Technology|Notes|
|---|---|---|
|Frontend|Angular (standalone components, signals)|Plain CSS, no UI library|
|Backend|Python FastAPI|OpenAPI docs at `/docs`|
|Database|**SQLite**|Zero setup. Switching to PostgreSQL is a `DATABASE_URL` change.|
|ORM|SQLAlchemy 2.0|Tables created at startup (`create_all`)|
|Validation|Pydantic|Request/response schemas|
|Auth|Demo account switcher (cookie)|No passwords — prototype only|
|Documents|Local folder outside web root|Metadata in the database|
|Testing|Pytest|Transitions, permissions, conflicts|

### Why SQLite instead of PostgreSQL?

- Anyone can run the prototype with no Docker or database server.
    
- SQLAlchemy keeps the code portable: `Numeric` money, UUIDs and timezone-aware timestamps are handled in the ORM layer.
    
- **Trade-off:** SQLite has weaker concurrent-write handling and no row locking. The conditional-update approach (§8) still gives correct conflict detection. A production deployment would use PostgreSQL.
    

---

## 4. Frontend Architecture — Angular

```
frontend/src/app/
├── core/
│   ├── api.service.ts          # typed HTTP calls
│   ├── auth.service.ts         # current user (signal), switch account
│   ├── role.guard.ts           # navigation only, not security
│   └── models.ts               # shared types
├── shared/
│   ├── status-badge/
│   ├── claim-timeline/
│   └── money.pipe.ts
├── claimant/
│   ├── my-claims/              # list
│   ├── submit-claim/           # form
│   └── claim-detail/           # timeline, respond to request, decision
├── staff/
│   ├── queue/                  # tabs: unassigned / mine / awaiting claimant / assessment / all
│   ├── claim-detail/           # actions shown per status
│   └── team-overview/          # tiles, liability strip, workload table
├── app.routes.ts
└── app.config.ts
```

### Routes

| Route | Role |
|---|---|
| `/claimant` | Claimant — my claims |
| `/claimant/new` | Claimant — submit claim |
| `/claimant/claims/:id` | Claimant — claim detail |
| `/staff` | Staff — claims queue |
| `/staff/claims/:id` | Staff — claim detail and actions |
| `/staff/team` | Staff — team overview |

The **header account switcher** is visible on every page. Switching account redirects to that role's home page.

---

## 5. Backend Architecture — FastAPI

```
backend/
├── app/
│   ├── main.py                 # app, routers, startup (create tables, seed)
│   ├── config.py               # settings (DATABASE_URL, storage dir, upload limits)
│   ├── database.py             # engine, session, Base
│   ├── models.py               # all tables
│   ├── schemas.py              # Pydantic request/response models
│   ├── deps.py                 # current user, role checks
│   ├── workflow.py             # transition table + conditional-update helper
│   ├── seed.py                 # demo users and claims across all statuses
│   └── routers/
│       ├── auth.py
│       ├── claims.py
│       ├── workflow.py
│       └── dashboard.py
├── storage/                    # uploaded files (git-ignored)
├── tests/
└── requirements.txt
```

### Routers

**auth** — List demo users, switch account, get current user.

**claims** — Submit claim, list claims (own claims for claimants; queue views for staff), claim detail (filtered for claimants), upload/download documents.

**workflow** — All status-changing actions. Every action goes through one helper that:

1. Checks the user's role and (for staff) that they are the assigned owner.
    
2. Checks the transition is in the allowed table.
    
3. Saves with a conditional update (§8) and writes the history entry in the same transaction.
    

**dashboard** — Team overview figures, built with `COUNT`, `SUM`, `GROUP BY` queries.

---

## 6. Database

### Tables

|Table|Purpose|
|---|---|
|`users`|Claimants and staff. `role` is a column (`claimant` / `staff`) — no roles table.|
|`claims`|Claim details, status, assignee, assessment, decision and settlement fields.|
|`information_requests`|Staff request and claimant response (max one open per claim).|
|`claim_history`|Audit trail of every action, with an `internal` flag.|
|`claim_documents`|File metadata and storage key.|

**Folded into `claims`** (one-to-one, no need for separate tables in a prototype): decision (outcome, approved amount, rejection reason, decided at/by) and settlement (payment reference, settled amount, settled at). Assignment history is kept in `claim_history`.

### Key `claims` columns

| Column | Notes |
|---|---|
| `id` | UUID, used in URLs |
| `reference` | Readable, unique (`CLM-20261206-4F2A`) |
| `claimant_id`, `assigned_to_id` | FK to `users` |
| `incident_type`, `incident_date`, `incident_location`, `description`, `policy_number` | Submission |
| `claimed_amount` | `Numeric(14,2)`, optional |
| `status` | One of the 7 lifecycle statuses |
| `estimated_liability`, `assessment_notes` | Internal |
| `approved_amount`, `rejection_reason`, `decided_at`, `decided_by_id` | Decision |
| `payment_reference`, `settled_amount`, `settled_at` | Settlement |
| `submitted_at`, `updated_at` | UTC |

### Rules

- Money uses `Numeric`, never floats.
    
- Timestamps are stored in UTC.
    
- Each action and its history entry are saved in one transaction.
    
- Files are stored outside any public folder and served only through an authorized endpoint.
    

---

## 7. Authentication & RBAC

### Demo Authentication

- `GET /api/auth/users` lists seeded demo users.
    
- `POST /api/auth/switch` sets an HTTP-only `cms_user` cookie with the chosen user's ID.
    
- Every request resolves the user from that cookie and returns `401` if missing.
    

> **Prototype only:** The cookie is not a secure credential, and there are no passwords or CSRF protection. A real deployment would use proper login, server-side sessions and CSRF tokens. What the prototype **does** demonstrate is that the backend, not the UI, decides what each user may do.

### Permission Rules

|Action|Claimant|Claims Staff|
|---|---|---|
|Submit claim|Yes|No|
|List / view claims|Own only|All|
|See internal history, estimates, notes|No|Yes|
|Respond to information request|Own claim, open request|No|
|Pick up|No|Unassigned, open claims|
|Release|No|Own assigned claim|
|Take over (reason required)|No|Any assigned open claim|
|Request info / assess / decide / settle|No|Assigned claims only|
|Upload document|Own open claim|Assigned claim|
|Download document|Own claim|Any claim|
|Team overview|No|Yes|

Responses: `401` not identified, `403` wrong role or not owner/assignee, `404` claim not visible to the user, `409` status conflict, `422` validation or illegal transition.

---

## 8. Workflow Integrity

### Transition Table

Defined once in `workflow.py` and used by every action (see Workflow doc §4):

```
Submitted            → Under Review
Under Review         → Information Required | Assessment | Rejected
Information Required → Under Review
Assessment           → Information Required | Approved | Rejected
Approved             → Settled
Settled, Rejected    → (final)
```

### Conflict Handling (double pick-up and similar)

Each action saves with a conditional update instead of "read, then write":

```sql
UPDATE claims
SET    assigned_to_id = :me, status = 'Under Review', updated_at = :now
WHERE  id = :id AND assigned_to_id IS NULL AND status = :expected_status
```

- If no row changed, someone else acted first → `409 Conflict` with the claim's current state.
    
- The UI shows a message (e.g. "Already picked up by Dana") and refreshes.
    
- The same pattern (`WHERE status = :expected_status AND assigned_to_id = :me`) guards every status change, preventing double approvals and actions from stale tabs.
    

### Validation

- Assessment: estimated liability > 0.
    
- Approval: approved amount > 0. Rejection: reason required.
    
- Settlement: settled amount = approved amount; payment reference required.
    
- Only one open information request per claim.
    
- Incident date not in the future.
    
- Uploads: PDF, JPEG, PNG, TXT only; max 10 MB.
    

---

## 9. API Endpoints

|Method|Endpoint|Purpose|Access|
|---|---|---|---|
|GET|`/api/auth/users`|List demo users for the switcher|Anyone|
|POST|`/api/auth/switch`|Act as a demo user|Anyone|
|GET|`/api/auth/me`|Current user|Identified|
|POST|`/api/claims`|Submit a claim|Claimant|
|GET|`/api/claims?view=unassigned\|mine\|awaiting_claimant\|assessment\|all`|List claims|Claimant (own) / Staff|
|GET|`/api/claims/{id}`|Claim detail (internal fields removed for claimants)|Owner / Staff|
|POST|`/api/claims/{id}/pickup`|Pick up|Staff|
|POST|`/api/claims/{id}/release`|Return to queue|Assigned staff|
|POST|`/api/claims/{id}/takeover`|Take over with reason|Staff|
|POST|`/api/claims/{id}/information-requests`|Request information|Assigned staff|
|POST|`/api/claims/{id}/information-requests/{rid}/response`|Respond|Claimant (owner)|
|POST|`/api/claims/{id}/assessment`|Record estimate and notes|Assigned staff|
|POST|`/api/claims/{id}/decision`|Approve or reject|Assigned staff|
|POST|`/api/claims/{id}/settlement`|Mark settled|Assigned staff|
|POST|`/api/claims/{id}/documents`|Upload document|Owner / Assigned staff|
|GET|`/api/claims/{id}/documents/{doc_id}`|Download document|Owner / Staff|
|GET|`/api/dashboard/team`|Team overview|Staff|

Every status-changing request includes `expected_status` (the status the user saw) for conflict detection.

---

## 10. Team Overview Queries

Definitions are in the Workflow doc §6. Implementation:

- **Status counts:** `SELECT status, COUNT(*) FROM claims GROUP BY status`.
    
- **Unassigned:** open claims `WHERE assigned_to_id IS NULL`.
    
- **Estimated (undecided):** `SUM(COALESCE(estimated_liability, claimed_amount, 0))` over `Submitted`, `Under Review`, `Information Required`, `Assessment`. Also count rows where `estimated_liability IS NULL`.
    
- **Approved, not yet paid:** `SUM(approved_amount)` where `status = 'Approved'`.
    
- **Paid to date:** `SUM(settled_amount)` where `status = 'Settled'`.
    
- **Workload:** `GROUP BY assigned_to_id` with conditional counts per status group.
    
- **Average days to decision:** average of `decided_at - submitted_at`, overall and per staff member (calculated in Python for SQLite portability).
    
- **Oldest open claims:** open claims `ORDER BY submitted_at LIMIT 5`.
    

---

## 11. Testing

Pytest with an in-memory SQLite database. Priority scenarios:

1. Claimant submits a claim; it starts as `Submitted` with a history entry.
    
2. Claimant cannot see another claimant's claim (`404`).
    
3. Claimant response never shows internal history or estimates.
    
4. Staff picks up a claim; a second pick-up returns `409`.
    
5. Non-assigned staff cannot act on a claim (`403`).
    
6. Illegal transitions are rejected (e.g. approve from `Under Review`).
    
7. Full path: submit → pick up → request info → respond → assess → approve → settle.
    
8. Early rejection from `Under Review`.
    
9. Take over requires a reason and is recorded in history.
    
10. Team overview figures match a known seeded dataset (no double counting).
    

The UI is checked manually in the browser against the full path above.

---

## 12. Cut for the Prototype

|Cut|Reason / replacement|
|---|---|
|PostgreSQL + Docker Compose|SQLite; switch via `DATABASE_URL`|
|Alembic migrations|`create_all` at startup|
|Passwords, server-side sessions, CSRF|Demo account switcher|
|Manager role|Team overview belongs to staff|
|`roles`, `claim_assignments`, `claim_decisions`, `settlements` tables|Role column; decision/settlement folded into `claims`; assignment history in `claim_history`|
|Background tasks, notifications|Claimants check status in the app|
|Playwright E2E|Manual browser check + API tests|
|Settlement progress states, partial payments|`Approved` → `Settled`|
|Approval authority limits|Documented risk|

---

## 13. Build Order (~5 hours)

| # | Work | Time |
|---|---|---|
| 1 | Backend: models, transition table, routers, seed data | 1.5h |
| 2 | Pytest suite | 0.5h |
| 3 | Angular: shell, switcher, claimant pages | 1h |
| 4 | Angular: staff queue and claim actions | 1h |
| 5 | Angular: team overview | 0.5h |
| 6 | Document upload, README | 0.5h |

If time runs short, document upload is cut first: claimants can answer requests in text.
