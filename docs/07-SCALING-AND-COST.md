# 07 — Scaling and Cost (only when needed)

Right now: **₹0 per month**. Live stack: Render free web service + Neon free
PostgreSQL (Singapore) + Brevo free SMTP (when enabled). Use the free stack
until a real limit hurts users. Then pay for one piece at a time. Prices are
rough and change — check provider pages.

Also first (free): connect the repo in Render's GitHub settings to get
auto-deploy on push, and tighten `ALLOWED_HOSTS` to the fixed hostname.

## Triggers: when to pay

| Sign it is time | Add this | Rough monthly cost |
|---|---|---|
| First visit after sleep is too slow for users | Render paid instance (no sleep) | $7 |
| More than a few hundred tickets per day, slow reports | Neon paid plan / bigger DB | $19 |
| Need real attachments (photos, screenshots) | Cloudflare R2 or AWS S3 storage (free tier exists, paid after) | $0–5 |
| Emails exceed the free daily limit | Brevo paid / Amazon SES | $9–15 |
| Need reminders ("SLA is about to end") | Cron/worker job (Render cron) or Celery + Redis | $7–19 |
| Several companies use the same app | Multi-tenant work + bigger instance | variable |
| Custom domain and professional image | Domain name | ~₹800–1,200 per year |

Total realistic first paid step: about $7 per month (paid web instance).
Full small-company setup: about $40–60 per month.

## Order of upgrades (cheap to costly)

1. Paid web instance — removes sleep. No code change.
2. Paid database plan — more storage and compute. No code change.
3. Attachments on object storage — add storage setting and `attachment` model.
4. Email provider upgrade — settings only.
5. Background worker for SLA warnings and escalations.
6. Multi-company (tenant) upgrade — add `company` model/field and filter in
   `services.py`; one database serves many companies.

## What is already prepared for this

- All settings come from environment variables. Moving hosts/database/email is
  config, not code.
- Business rules live in `apps/tickets/services.py`, not in views. Adding tenant
  filters, assignment rules or escalation means changing one layer.
- `Dockerfile` allows moving to any container host (Railway, Fly.io, VPS).
- Reports use the ORM, so a database upgrade keeps them working.
- Tests cover the ticket workflow, so refactors are safer.

## Possible business model later (optional)

- **Free**: one team, up to N open tickets.
- **Paid per agent**: more agents, custom SLA, attachments, WhatsApp/Teams alerts,
  custom domain, CSV export, reports history.
- **Paid for organisations**: multiple companies, single sign-on, priority
  support.

Do not build billing until real users ask for it.
