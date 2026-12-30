# 05 — Tech Choices

Every tool here is free and open source. Nothing needs a card.

## Python 3.12+ and Django 6

- User knows Python. Django is the most complete Python web framework.
- Built-in: ORM (SQL without hand-written queries), auth, sessions, admin,
  migrations, forms, security (CSRF, password hashing, clickjacking).
- Django admin gives the manager role a free back office.
- Large job market. "Django" is a common keyword in Python backend jobs.

## PostgreSQL (production) and SQLite (development)

- PostgreSQL is a real production database, and it is free to use on Neon or
  Supabase free plans.
- SQLite is built into Python. Local development needs zero setup.
- The same ORM code works on both, so local work is close to production.
- PostgreSQL supports row-level locks, strong constraints and good indexes —
  needed for safe ticket claiming and reports.

## Server-rendered templates + Bootstrap 5 (CDN)

- No separate frontend build, no Node.js on the server. Less to deploy and less
  memory on free hosts.
- Bootstrap from jsDelivr CDN is free and makes pages usable on phones.
- If a richer UI is needed later, add JSON API endpoints (Django REST Framework)
  and a separate frontend. The services layer stays the same.

## Gunicorn + WhiteNoise

- Gunicorn runs Django in production. WhiteNoise serves static files, so no
  separate web server is needed on free hosting.

## dj-database-url and environment variables

- One `DATABASE_URL` string sets the database. Moving from SQLite to Neon or
  from Neon to a paid database is a config change, not a code change.
- Secrets stay out of git.

## Email via SMTP (console in development)

- Development: Django prints emails to the terminal. Zero setup.
- Production: Brevo free plan gives a daily email allowance with SMTP.
- No email provider code is tied into the app — only Django email settings.

## What was NOT chosen and why

| Tool | Why not now |
|---|---|
| React / Next.js frontend | Extra build, extra hosting, no gain for this MVP |
| Celery + Redis | Free hosts rarely keep a worker and Redis free; add when reminders need it |
| Docker for hosting | Local Dockerfile is ready, but free hosts here deploy Python directly |
| MongoDB | Ticket data is relational; joins and aggregates are natural in SQL |
| ServiceNow / paid ITSM | The goal is to learn and build; also they cost money |

## Decision rule for the future

Add a paid service only when a real limit is hit, and only behind a setting.
The list of triggers and prices is in `07-SCALING-AND-COST.md`.
