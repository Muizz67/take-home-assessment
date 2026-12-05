# Lists of what I did


Started at ~10:30 pm - Saturday
- Understanding the problem, workflow, what should be added here [Early notes](journal/early-notes.md).

11:06 pm
- Created GitHub repo
- Brainstorming with ChatGPT (free)

## ChatGPT
BRAINSTORMING PROMPTS
```
I have this problem that I have to solve, create a structure for me to understand what I should do

1. Claimants submit by phone or email and wait with no visibility into what is happening
2. Claims staff manage incoming work from shared inboxes and spreadsheets, with no consolidated view of their workload. Managers have no real-time picture of outstanding claims or liability exposure.

Claimants need to be able to report an incident, track their claim, provide additional information when asked, and receive decision.

Claims staff need to be able to pick up incoming claims, review and assess them, progress claims to settlement or rejection, and see their team's workload and performance.

Both user types access the same Angular application
```

```
Here is my note regarding this topic, revise this

[[Early Notes]]
```

Revising on Workflow, Architecture.
After verified, proceed with the next two with similar prompts.
```
Explain to me about the workflow, in layman terms and also in a very short form.
```

Create md for all three mentioned
```
Create me a markdown of workflow in depth. Make sure to not include any unnecessary feature
```

There are misinformation where it expects manager to make certain approval/rejections. I stated that manager role only review the team and can see claims or liability exposure. While claims staff will handle all approval/rejection decision

I tried creating UI/UX too, but the result is not satisfying. So I'll let Claude handle it
WHY?
- It only recommended UX to me while giving me some irrelevant screenshots
- It wrote the UI as a text only, in which I can't modify the way I like it (it is free so I can't link it to any web design app. eg: Figma)
- It do specify what should be on Dashboard (assigned to me, unassigned claims, priority actions), but it doesn't specify on how to actually display those points

11:52pm 
- Adding workflow and architecture markdown to Claude folder in the app
- Add skills required - ponytail (to keep AI from over-engineering)
- Continuation of brainstorming with Claude, ensuring alignment

## Claude
STARTING PROMPTS
```
I already have 2 markdowns ready for this app. Here is the early instruction of what should I do on the app. [[Claims Management System — System Architecture]] [[Claims Management System — Workflow]]
```

But it actually started creating it. I stopped, and instead asked for it to understand, criticize and discuss with me first
```
I'm actually asking you to understand it first before building it. And criticize my idea along the way before creating anything
```

There are a few problems in the docs I sent to Claude, it mentioned this primarily
1. Your docs contradict the brief on one requirement "see their team's workload and performance."
	- I told Claude that I am also not sure for this. I follow Claude's recommendation of give staff to see it and manager to read only
2. Gaps in the workflow
	- This will be forwarded to next prompt because it is listed a lot of gaps in the workflow
3. A lot of things missing from design
	- I stated what should be done from the missing information
4. Too much for a take home
	- Im surprised that it mentioned this, its just my repo name. But, it mentioned three things
		- A roles table for three fixed roles. A column on the user is enough.
		- BackgroundTasks and a "worker" with no real job to do. Drop both.
		- Six backend modules for about 15 endpoints. Three or four routers would do.
		- Playwright, unless you keep it to one happy-path test.
	- Decided to go along with everything it suggested

I also mentioned regarding accounts

```
this is a "prototype" software. So how I'm thinking of tackling this is I can toggle between accounts on settings page for testing purpose
```

It mentioned that these are the things that are not included during this assessment
- Passwords, server-side sessions and CSRF (replaced by the switcher)
- Alembic (tables are created at startup)
- The `roles` table
- Background tasks and notifications
- Playwright
- The Manager role
- Settlement-progress states

Although I wouldn't agree with playwright, but it suggested a small pytest suite. So I follow along.

Manager role dropped due to
- Manager role only interacts with management dashboard (similarly like claims staff)

The DB should be changed due to not setting up Docker. I had one but due to time crunch, I decided to skip it and change DB

So initial plan of using PostgreDB changed onto SQLite

12:46 pm
- Completed Brainstorming with Claude, 
- Update both md for reference.
- Proceed with building

~1:10pm
- Claude completed building the code
- Claude shows flow process, I verified that it follows instruction regarding to the original docs
- Adds documentation and AI Working Journal