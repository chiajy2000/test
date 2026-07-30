# Justly — Privileged AI Legal Counsel (UI/UX prototype)

A front-end **flow prototype** for the first AI legal chatbot that carries
attorney–client privilege with its users. This deliverable focuses on the
**UI/UX flow only** — there is no backend, no real AI, and no data is stored
or transmitted. Chatbot replies are scripted to demonstrate the experience.

> No landing page is included, per scope. The flow starts at the in-product
> introduction/onboarding screen.

## Run it

Open `index.html` in any modern browser (no build step, no dependencies):

```bash
# from the repo root
python3 -m http.server 8000
# then visit http://localhost:8000/
```

## The flow

1. **Welcome + sign up** (`#screen-intro`) — benefits of the platform and
   account creation with **email + phone**. Clarifies that creating an
   account does not by itself form an attorney–client relationship.
2. **Case type** (`#screen-eligibility`) — Justly takes **personal injury
   only**. Non-PI selections are gracefully turned away.
3. **Retainer** (`#screen-retainer`) — the representation agreement, with the
   required representations shown **prominently** as highlighted callouts:
   - the matter **is a PI case** and Justly represents **only the PI portion**;
   - a **20% contingency fee** (vs. the traditional ~40%) because of AI;
   - a to-the-best-of-knowledge representation that the **accident was within
     the last 2 years** with **no known statute-of-limitations issues**;
   - fields to enter the **state** and **date** of the accident (with a live
     warning if the date is >2 years ago);
   - **contact authorization** for Justly and its partner law firms.

   Signing requires each acknowledgment box + a typed signature.
4. **Chatbot portal** (`#screen-portal`) — the privileged chat:
   - a **guided intake** (checklist sidebar + suggestion chips) steers the
     client through what we need, while an "ask anything" set of chips and a
     free-text box make clear they're **not** boxed in;
   - **document upload** (mocked file chips);
   - **lawyer-escalation** — nuanced questions ("what's my case worth?",
     "who's at fault?", "should I settle?") are detected and answered with a
     handoff-style message rather than risky auto-advice, protecting the firm
     from giving bad/unprofessional legal advice;
   - a **"Talk to my legal team"** button offering live chat or a scheduled
     callback.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | Markup for all four screens + the handoff modal |
| `styles.css` | Design system and layout |
| `app.js` | Screen routing, retainer validation, scripted chatbot, escalation & handoff |

## Not in scope (intentionally)

Real authentication, e-signature/legal execution, actual AI, secure document
storage, conflict checks, payments, and jurisdiction-specific statute logic.
The prototype simulates these to communicate the intended experience.
