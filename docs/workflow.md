## 1. System Overview

The Claims Management System (CMS) replaces phone/email submissions, shared inboxes and spreadsheets with one platform for two user roles:

1. **Claimant** — Reports incidents, tracks their claims, provides additional information when asked and receives decisions.
    
2. **Claims Staff** — Picks up incoming claims, reviews and assesses them, progresses them to settlement or rejection, and sees the team's workload, performance and liability exposure.
    

Both roles use the same Angular application. Pages and permissions depend on the user's role, and the backend enforces every permission.

> **Prototype scope:** This is a prototype built in ~5 hours. There is no password login — a header account switcher lets the tester act as any seeded user (see §9).

> **Design decision — no Manager role:** The brief gives team workload/performance to claims staff, so there is no separate Manager role. Liability exposure (a problem named in the brief) is shown on the staff Team Overview page.

---

# 2. Claimant Workflow

**Objective:** Let claimants submit incidents, track their claims and receive decisions without repeatedly contacting claims staff.

### Step 1: Submit a Claim

The claimant completes a claim submission form.

| Field | Required |
|---|---|
| Incident type (Motor, Property, Travel, Health, Liability, Other) | Yes |
| Incident date (not in the future) | Yes |
| Incident location | Yes |
| Description | Yes |
| Amount claimed | Optional |
| Policy number (free text, not validated) | Optional |
| Supporting documents | Optional (if time allows) |

**System actions:**

- Validate submitted information.
    
- Create a new claim record.
    
- Generate a readable claim reference (e.g. `CLM-20261206-4F2A`).
    
- Set initial status to `Submitted` and record it in claim history.
    

### Step 2: Track Claim

The claimant's dashboard lists their own claims only.

Information displayed:

- Claim reference number.
    
- Submission date.
    
- Current claim status.
    
- Claim progress and history (**claimant-visible entries only** — internal staff notes and liability estimates are never shown).
    

### Step 3: Provide Additional Information

When staff request more information, the claim status changes to `Information Required`.

The claimant can:

- View the staff member's request.
    
- Write a response.
    
- Upload additional supporting documents (if time allows).
    

**System actions:**

- Save the response against the open information request.
    
- Record the response in claim history.
    
- Update claim status to `Under Review`.
    
- Make the response visible to the assigned staff member.
    

### Step 4: Receive Claim Decision

Possible outcomes:

- **Approved:** Shows the approved amount. Status `Approved` means "settlement pending".
    
- **Rejected:** Shows the rejection reason.
    

Once the payment is made, the status becomes `Settled` and the claimant sees the settled amount and date.

---

# 3. Claims Staff Workflow

**Objective:** Give claims staff one workspace to receive, review, assess and resolve claims, and to see the team's workload.

### Step 1: View the Claims Queue

Staff can **read every claim**, but can only **act on claims assigned to them**.

Queue views:

- Unassigned (open claims with nobody assigned — new `Submitted` claims and released claims).
    
- My claims.
    
- Awaiting claimant (`Information Required`).
    
- In assessment (`Assessment`).
    
- All claims.
    

### Step 2: Pick Up a Claim

Staff pick up an unassigned claim.

**System actions:**

- Assign the claim to the staff member.
    
- Change status `Submitted` → `Under Review` (a released claim keeps its current status).
    
- Record the assignment in assignment history and claim history.
    

**Concurrency rule:** Pick-up succeeds only if the claim is still unassigned at the moment of saving. If someone else got there first, the API returns `409 Conflict` and the UI shows "Already picked up by <name>" and refreshes the queue.

### Step 3: Release or Take Over a Claim

Fixes the "claim stuck with someone who is away" problem.

- **Release:** The assigned staff member returns the claim to the queue (it keeps its current status, unassigned).
    
- **Take over:** Any staff member can take an assigned claim from a colleague by giving a **mandatory reason**. The reason is written to claim history.
    

Resolved claims (`Settled`, `Rejected`) cannot be released or taken over.

### Step 4: Review Claim

The assigned staff member reviews:

- Claimant details.
    
- Incident information, amount claimed and policy number.
    
- Supporting documents.
    
- Information requests and responses.
    
- Full claim history (including internal entries).
    

### Step 5: Assess Claim

**Path A — Additional information required** (from `Under Review` or `Assessment`)

1. Staff write what is needed.
    
2. Status changes to `Information Required`.
    
3. Only **one open information request** may exist at a time.
    
4. When the claimant responds, the claim returns to `Under Review`. If it had already been assessed, staff record the assessment again.
    

**Path B — Record assessment** (from `Under Review`)

1. Staff enter the **estimated liability** (required) and assessment notes.
    
2. Status changes to `Assessment`.
    
3. The estimate and notes are **internal** — never shown to the claimant.
    

**Early rejection** (from `Under Review`)

A clearly invalid claim can be rejected without an assessment. A reason is required.

### Step 6: Make Claim Decision

Staff have final authority to approve or reject (from `Assessment`).

**Approved:** approved amount required → status `Approved`.

**Rejected:** reason required → status `Rejected`, claim closed.

> **Known prototype shortcut:** One staff member can approve any amount. A real system would need authority limits or a second approver for large amounts.

### Step 7: Complete Settlement

For `Approved` claims:

1. Staff record a payment reference.
    
2. The settled amount **equals the approved amount**. There is one settlement per claim.
    
3. Status changes to `Settled`.
    

### Step 8: View Team Overview

Staff can see team workload, performance and liability exposure (see §6).

---

# 4. Overall Claim Lifecycle

|Status|Description|
|---|---|
|Submitted|Received, not yet picked up.|
|Under Review|Assigned staff member is reviewing it.|
|Information Required|Waiting for the claimant to respond to a request.|
|Assessment|Liability estimated; awaiting a decision.|
|Approved|Approved; settlement (payment) pending.|
|Settled|Payment completed. Final.|
|Rejected|Rejected with a reason. Final.|

## Status Transitions

These are the **only** allowed transitions. The backend rejects anything else.

| From | To | Trigger | Who |
|---|---|---|---|
| Submitted | Under Review | Pick up | Staff |
| Under Review | Information Required | Request information | Assigned staff |
| Under Review | Assessment | Record assessment (estimate required) | Assigned staff |
| Under Review | Rejected | Early rejection (reason required) | Assigned staff |
| Information Required | Under Review | Respond to request | Claimant (owner) |
| Assessment | Information Required | Request information | Assigned staff |
| Assessment | Approved | Decision (amount required) | Assigned staff |
| Assessment | Rejected | Decision (reason required) | Assigned staff |
| Approved | Settled | Record settlement (payment reference) | Assigned staff |

```
Submitted
    | pick up
    v
Under Review <------------------------------+
    |        \                              |
    |         +--> Rejected (early)         | claimant responds
    |                                       |
    +---- request info ----> Information Required
    |                               ^
    | record assessment             | request info
    v                               |
Assessment -------------------------+
    |
    +---- approve ----> Approved ---- settle ----> Settled
    |
    +---- reject -----> Rejected
```

**Optimistic concurrency:** Every status change saves only if the claim is still in the status the user loaded. Otherwise the API returns `409 Conflict`. This prevents double pick-ups, double approvals and conflicting actions from two tabs.

---

# 5. Claim History & Visibility

Every action writes a history entry: actor, action, from-status, to-status, note, timestamp, and an **`internal` flag**.

| Entry | Internal? |
|---|---|
| Claim submitted | No |
| Picked up / released / taken over | Yes (claimant just sees the status) |
| Information requested / responded | No |
| Assessment recorded (estimate, notes) | **Yes** |
| Approved (amount) / Rejected (reason) | No |
| Settled | No |

Claimants receive only non-internal entries. Status changes are always visible to the claimant.

---

# 6. Team Overview Page (Staff)

All figures are **all-time** and calculated from claim records when the page loads. A **Refresh** button and an "as of <time>" label stand in for real-time updates.

## Metric Definitions

| Metric | Definition |
|---|---|
| Open | Every status except `Settled` and `Rejected` |
| Unassigned | Open claims with nobody assigned |
| With staff | `Under Review` + `Assessment` |
| Awaiting claimant | `Information Required` |
| Awaiting settlement | `Approved` |
| Resolved | `Settled` + `Rejected` |
| Average time to decision | Days from submission until approved or rejected. It measures what staff control; payment timing is a separate step, and rejected claims never reach `Settled`. Time spent waiting on the claimant is included. |

## Liability Exposure

| Figure | Definition |
|---|---|
| **Estimated (undecided)** | For open claims without a decision: staff estimate if assessed, otherwise the amount claimed. Shows "N not yet assessed" next to it. |
| **Approved, not yet paid** | Sum of approved amounts on `Approved` claims. |
| **Outstanding exposure** | Estimated + Approved not yet paid. |
| **Paid to date** | Sum of settled amounts. Shown **separately** — paid money is not exposure. |

Once a claim is approved, only its approved amount counts (its estimate no longer does), so nothing is counted twice. Rejected claims count as 0.

## Layout (top to bottom)

1. **Count tiles:** Open · Unassigned · Awaiting claimant · Awaiting settlement.
    
2. **Liability strip:** Estimated + Approved not yet paid = **Outstanding**, with Paid to date set apart.
    
3. **Workload table**, one row per staff member: active claims, awaiting claimant, resolved, average days to decision, with a CSS bar for active load.
    
4. **Oldest open claims:** top 5 by age.
    
5. **Refresh button** and "as of" timestamp.
    

---

# 7. Responsibilities

|Responsibility|Claimant|Claims Staff|
|---|---|---|
|Submit claim|Yes|No|
|View claims|Own only|All (read)|
|Act on a claim|Respond to own requests|Assigned claims only|
|Pick up unassigned claim|No|Yes|
|Release own claim / take over (with reason)|No|Yes|
|Request additional information|No|Yes|
|Provide additional information|Yes|No|
|Record assessment|No|Yes|
|Approve / reject|No|Yes|
|Record settlement|View|Yes|
|See internal notes and estimates|No|Yes|
|View team workload, performance and liability|No|Yes|

---

# 8. End-to-End Workflow Summary

1. **Claimant submits a claim**; the system creates it with a reference and status `Submitted`.
    
2. **Staff see it in the Unassigned queue** and one picks it up (`Under Review`).
    
3. **Staff review** and either request information, record an assessment, or reject early.
    
4. **Claimant responds** to any request; the claim returns to `Under Review`.
    
5. **Staff decide**: approve with an amount, or reject with a reason.
    
6. **Approved claims are settled** with a payment reference (`Settled`).
    
7. **Claimants track progress** throughout, seeing only claimant-visible history.
    
8. **Staff monitor the team** on the Team Overview page: workload, time to decision and liability exposure.
    

---

# 9. Prototype Shortcuts & Out of Scope

| Item | Prototype approach |
|---|---|
| Authentication | Header account switcher, no passwords. The backend still identifies the user on every request and enforces their role. |
| Account registration | None; demo users are seeded. |
| Manager role | Dropped; team view belongs to staff. |
| Approval authority limits | Not built (documented risk). |
| Insurance policy / coverage check | Free-text policy number only, not validated. |
| Notifications (email) | Not built; claimants check status in the app. |
| Settlement progress states | `Approved` = pending, `Settled` = paid. |
| Partial settlements, appeals, reopening, withdrawal | Out of scope. |
| Real-time updates | Manual refresh. |
