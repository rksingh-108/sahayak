# 04 — Architecture

## Shape of the app

Server-rendered Django app. No separate frontend. The browser gets HTML from
Django templates. This keeps the MVP small and cheap to host.

```
Browser
  │  HTTPS
  ▼
Gunicorn (web server)  ──►  Django (config/)
                               │
                    ┌──────────┼───────────┐
                    ▼          ▼           ▼
               accounts/    tickets/    templates/
                 views       views        HTML
                    │          │
                    └────┬─────┘
                         ▼
                    services.py (business rules, transactions)
                         │
                         ▼
                 Django ORM ──► PostgreSQL (Neon/Supabase) or SQLite (dev)
```

- **Views** only check access and call services. They do not contain business rules.
- **Services** (`tickets/services.py`) hold all ticket state changes inside
  `transaction.atomic()`. This is the place to add rules later.
- **Models** hold fields and simple queries.
- **Templates** show data. Bootstrap 5 comes from a free CDN.

## Folder structure

```
sahayak/
├── manage.py
├── requirements.txt
├── .env.example           # env variable names, no secrets
├── build.sh               # commands the free host runs at deploy
├── render.yaml            # free deploy blueprint (Render)
├── Dockerfile             # run anywhere later
├── docs/                  # this documentation
├── config/
│   ├── settings/
│   │   ├── base.py        # shared settings, reads env
│   │   ├── dev.py         # SQLite, console email, DEBUG on
│   │   └── prod.py        # PostgreSQL from DATABASE_URL, WhiteNoise, HTTPS
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   ├── accounts/          # custom user, signup, login, logout, admin
│   │   ├── management/commands/seed_demo.py
│   │   └── ...
│   └── tickets/           # tickets, comments, events, SLA, services, reports
│       ├── services.py
│       ├── sla.py
│       ├── admin.py
│       ├── views.py
│       ├── forms.py
│       └── templates/tickets/
├── templates/             # base.html, registration/
└── static/css/app.css
```

Why `apps/` folder: apps are grouped by feature. Adding `assets/`, `kb/` or
`billing/` later is a new folder, not a change to existing code.

## Environment-based configuration

Every external service is set by environment variables, never hard-coded:

| Variable | Development | Production (free) | Paid change later |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | `config.settings.prod` | same |
| `DATABASE_URL` | not set → SQLite | Neon free Postgres | Neon paid / RDS |
| `SECRET_KEY` | dev default | random, from host | same |
| `DEBUG` | `True` | `False` | same |
| `ALLOWED_HOSTS` | localhost | `.onrender.com` (live host: `sahayak-3s3p.onrender.com`) | custom domain |
| `EMAIL_URL` / SMTP vars | console | Brevo free SMTP | paid email service |
| `TIME_ZONE` | `Asia/Kolkata` | `Asia/Kolkata` | same |

## How the paid move works without a rewrite

1. **Web host**: Render free → Render paid / Railway / VPS. Only the start
   command changes. `Dockerfile` is ready for any container host.
2. **Database**: save `DATABASE_URL` to the new database and run `migrate`.
   Code does not change.
3. **Email**: change SMTP variables. Code does not change.
4. **Files** (when attachments arrive): store code must go behind Django's
   storage setting. Swap local disk for S3-compatible storage by env later.
5. **Several companies**: add a `company` foreign key on user and ticket. The
   `services.py` layer is the single place to enforce company filtering.
6. **Background jobs** (SLA reminders): today a management command. Move to a
   worker or cron service when paid.

## Request flow example: agent claims a ticket

1. Agent clicks "Claim" on the ticket page.
2. View checks role = agent or manager.
3. `services.claim_ticket(ticket_id, agent)` starts a transaction.
4. It loads the ticket with `select_for_update()`.
5. If status is not `open`, it fails with a clear error.
6. It sets assignee, status = `assigned`, writes a `TicketEvent`, sends an
   email after commit.
7. The view redirects back to the ticket page with a message.
