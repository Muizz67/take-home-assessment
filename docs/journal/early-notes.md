# Problem Statement

1. Claimants -> submit by phone or email **(separate workspace)** -> no visibility
2. Claims Staff -> Manage incoming work from shared inboxes and spreadsheet **(separate workspace)** -> No visibility
3. Managers -> **No real-time picture** of outstanding claims or liability exposure

# What should be added

1. Claimants -> Report incident, track claim, provide additional info, receive decision
2. Claims staff -> Pick up incoming claims, review and access claims, progress claims to settlement or rejection, see team's workload and performance
3. Manager - Should be able to see any outstanding claims or liability exposure (just dashboard I think)

### To answer questions
- Core entities?
- Backend should be 1 application, but multiple services
	- This is for failure prevention, because if one of the backends fails, others should work as intended
- Synchronous should be anything that is real-time - manager features. Event-driven should be occur after claimants / staffs click something on the app.
- Contract between frontend and backend?
- Handle async nature claims processing across both tiers?
- Claims Staff should see for effective workload:-
	- See pending workload
	- Progress to settle/reject
	- Dashboard for team's workload & performance
- What does system need to know liability exposure?

# Possible Solutions

1. Connection between phone/email onto web
2. Dashboard for claims staff and form filling for claimants

# Tech Stack

- Frontend : Angular
- Backend : Python since most comfort
- Communication : REST API
- Database : PostgreSQL

User Page
- Form to report claim
- Claim Tracker
	- Check status
	- Add info
	- Receive decision

Admin Page
- Dashboard
	- Team Workload & Performance
	- Claims received from claimants
- Preview claims
	- Progress claims to settlement or rejection

# Workflow

### Claimant
1. Submit report
2. Claim created
3. Track claim
4. Add information
5. Receive decision

### Claim staff
1. View compiled claim
2. Pick up claim
3. Review claim
4. Determine claim
5. Request additional info/make decision
6. Resolve claim

### Manager
1. See dashboard
	1. Total outstanding claim
	2. Claim pending (staff)
	3. Claim pending (claimant)
	4. Team workload and processing time
	5. Total liability exposure

# Planning

1. CREATE THESE 3 DOCUMENTS
	1. Workflow
	2. Architecture
	3. UI/UX