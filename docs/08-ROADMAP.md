# 08 — Roadmap

## Phase 0 — Docs (done)
- Purpose, requirements, database design, architecture, tech choices, free
  deployment, scaling and cost, roadmap.

## Phase 1 — MVP (building now)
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

## Phase 2 — Deploy and first users
- Deploy: Render free web service + Neon free PostgreSQL.
- Create manager and agent accounts. Use it in a college lab or IT desk.
- Collect feedback, fix bugs, keep backups (`pg_dump` schedule free or manual).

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
- Free host sleeps when idle.
- No attachments in MVP.
- Tests run on SQLite; PostgreSQL is used in production.
