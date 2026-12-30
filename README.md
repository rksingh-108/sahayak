# Sahayak — Internal IT Helpdesk

Employees open support tickets. IT support agents claim and resolve them.
Managers see reports. Built with Django + PostgreSQL. Runs at zero cost on free
hosting.

**Live:** https://sahayak-3s3p.onrender.com
(Free host: first visit after 15 idle minutes can take 30–50 seconds.)

Read the full docs in [`docs/`](docs/README.md).

## Features (MVP)

- Roles: Employee, Support agent, Manager (role-based access everywhere)
- Ticket flow: Open → Assigned → In progress → Waiting on user → Resolved → Closed,
  plus reopen and unassign
- Concurrency-safe claiming (database row lock, one agent per ticket)
- SLA deadlines by priority (High 1h/4h, Medium 4h/24h, Low 8h/72h) and overdue flags
- Public replies and internal notes (hidden from employees)
- Full audit history for every ticket
- Role dashboards and manager reports (SQL aggregates: workload, avg resolution,
  tickets per day, overdue list, by status/category/priority)
- Email alerts on assign, wait, resolve, close, reopen and new replies
  (off until Brevo SMTP variables are set)
- Django admin, `/healthz/` check, demo seed command, tests

## Local run

```bash
cd sahayak
python -m venv .venv
.venv/Scripts/activate          # Windows; on Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in with a demo account printed by
`seed_demo` (for example `manager@sahayak.test` / `Manager@12345`).

## Tests

```bash
python manage.py test
```

## Deploy (free)

See [`docs/06-FREE-DEPLOYMENT.md`](docs/06-FREE-DEPLOYMENT.md).

Current setup:
- **Render** free web service `sahayak` (Oregon), deployed from the public
  GitHub repo through a Blueprint (`render.yaml` + `build.sh`).
- **Neon** free PostgreSQL, project `sahayak`, region Singapore.
- **Brevo** free SMTP for email alerts (setup steps in the deploy doc; off now).

Because the Blueprint uses the public repo URL, **pushes do not auto-deploy**.
After each push: Render → `sahayak` → **Manual Deploy → Deploy latest commit**.

## Project layout

```
config/        settings (base/dev/prod), urls, wsgi, asgi
apps/accounts/ custom user, signup/login, seed_demo command
apps/tickets/  models, sla, services (business rules), views, forms, tests
templates/     base + page templates (Bootstrap 5 via CDN)
static/        app CSS
docs/          full documentation (purpose, design, deployment, scaling)
```

## Moving to paid later

All environment-specific pieces (database, email, host, secrets) are read from
environment variables. See [`docs/07-SCALING-AND-COST.md`](docs/07-SCALING-AND-COST.md).
