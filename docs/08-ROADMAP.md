# 08 — Roadmap

## Phase 0 — Docs (done)
- Purpose, requirements, database design, architecture, tech choices, free
  deployment, scaling and cost, roadmap.

## Phase 1 — MVP (done)
- Django project, split settings, PostgreSQL-ready config.
- Custom user with roles: employee, agent, manager.
- Signup, login, logout.
- Ticket create, list with filters and search, detail page.
- Service layer: claim, assign, start, wait, resume, resolve, close, reopen,
  unassign — all concurrency-safe, all logged as events.
- Public comments and internal notes.
- SLA deadlines and overdue detection.
- Dashboards per role, manager reports page (SQL aggregates).
- Email notifications on assign, resolve, close and new public reply.
- Django admin, health check, seed command, tests.
- Free deploy files: `render.yaml`, `build.sh`, `Dockerfile`, `.env.example`.

## Phase 2 — Deploy and first users (live, inviting users now)
- Live at https://sahayak-3s3p.onrender.com (Render free, Oregon) with Neon
  free PostgreSQL (Singapore). Public-repo Blueprint deploy: manual deploy only.
- Manager account created. Sample ticket open for a quick workflow demo.
- Next: invite the first 10 users, add agents, collect feedback.
- Enable Brevo free SMTP for email alerts. Keep backups (Neon history; manual
  `pg_dump` when needed).

## Phase 3 — Useful extras (still free)
- Password reset and email verification.
- CSV export of reports.
- Knowledge base from solved tickets.
- SLA warning emails via a free cron.

## Phase 4 — Paid readiness (only when needed)
- Attachments on object storage.
- Multi-company support.
- Background worker, paid instance, paid database.
- Custom domain, branding, billing per plan.

## Known limits to keep honest
- Free host sleeps after 15 min idle; first visit is slow.
- Render free plan has no Shell; admin commands run locally against Neon.
- Public-repo Blueprint does not auto-deploy on push; use Manual Deploy.
- Email alerts stay off until Brevo SMTP variables are set.
- No attachments in MVP.
- Tests run on SQLite; PostgreSQL is used in production.
