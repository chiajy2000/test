# Lodestar Competition Counsel — marketing site

A static marketing website for a boutique litigation firm that helps AI
companies respond, cost-efficiently, to competitors using unfair competitive
methods (trade-secret theft, false advertising, tortious interference, and
related conduct).

The defining feature is **transparent, published pricing** for each stage of
escalation — from a flat-fee case assessment through demand letters and
pre-suit resolution — plus a **contingency / hybrid option** for cases that are
strong enough on the merits for the firm to reduce or waive upfront fees.

The content is written to be **legally compliant and non-frivolous**: it grounds
every service in recognized legal claims, emphasizes a merit-first screen, and
carries the attorney-advertising and no-attorney-client-relationship disclaimers
such a site requires.

> **Note:** "Lodestar Competition Counsel" is a fictional firm. The site is a
> demonstration and is not a solicitation or legal advice.

## Pages

| File | Purpose |
| --- | --- |
| `index.html` | Landing page: problem framing, practice areas, transparent pricing tiers + contingency, process, responsible-advocacy guardrails, FAQ |
| `pricing.html` | Full fee schedule: escalation-ladder table, contingency/hybrid detail, and a breakdown of costs not covered by fees |
| `approach.html` | The firm's merit-first methodology and where it draws the line between actionable conduct and lawful competition |
| `contact.html` | Confidential intake form (front-end demo — does not transmit data) |
| `assets/styles.css` | Design system and all page styles |
| `assets/main.js` | Mobile nav, footer year, and demo form handling (no dependencies) |

## Running it

No build step. Open `index.html` directly, or serve the folder:

```bash
python3 -m http.server 8000
# then visit http://localhost:8000
```

## Design notes

- Single vanilla HTML/CSS/JS stack — no frameworks, no external requests.
- Responsive down to mobile with a collapsing nav.
- Legal footing is stated explicitly (DTSA, Lanham Act § 43(a), tortious
  interference, state unfair-competition statutes, Rule 11) to keep the
  positioning credible and non-frivolous.
- Pricing figures are illustrative and clearly marked as governed by a written
  engagement letter.

## Customizing for a real firm

Before any real-world use, replace the placeholder firm name, contact details
(`intake@lodestarcounsel.example`, phone), and fee figures, wire the intake form
to a real backend, and have licensed counsel review all content against the
attorney-advertising and solicitation rules of every jurisdiction where the firm
practices.
