# 06 — Free Deployment (zero cost)

Goal: the app runs on the internet, real users can open it, and no card is
needed. Free limits change. Check each provider's pricing page before signup.

## Plan

| Piece | Free service | Why |
|---|---|---|
| Web app | Render — Free Web Service | Deploys Django directly from GitHub |
| Database | Neon — Free plan (PostgreSQL) | Does not expire like Render's free Postgres (30 days) |
| Email | Brevo — Free plan (SMTP) | Daily free emails for assign/resolve alerts |
| Code | GitHub | Render deploys from the repo |
| Domain | `*.onrender.com` | Free subdomain. Custom domain comes later |

Local machine: Python venv + SQLite. No Docker, no paid tools.

## Limits to expect (free plan)

- Render free web service sleeps after **15 minutes** with no traffic. The next
  request is slow (cold start, tens of seconds). This is fine for 10–50 users.
- Render gives **750 instance-hours** per month on free services.
- Neon free plan: small storage (about 0.5 GB) and a monthly compute limit.
  The database sleeps when idle and wakes on the next query.
- Brevo free plan: a daily email limit (about 300 per day).
- SQLite on Render is **not** used in production because the disk is temporary.

> Check current numbers at signup: render.com/pricing, neon.com/pricing,
> brevo.com/pricing. If a limit changes, update this file and `render.yaml`.

## Steps (what will be done at deploy time)

1. Push the `sahayak/` folder to GitHub (public repo is fine; no secrets inside).
2. Create a Neon project. Copy the connection string (`postgresql://...`).
3. On Render: **New → Blueprint**, pick the repo. `render.yaml` creates the web
   service with `build.sh`.
4. Set these environment variables on Render:
   - `DATABASE_URL` = Neon connection string
   - `SECRET_KEY` = random long string (Render can generate it)
   - `DEBUG` = `False`
   - `DJANGO_SETTINGS_MODULE` = `config.settings.prod`
   - `ALLOWED_HOSTS` = the onrender.com hostname
   - `CSRF_TRUSTED_ORIGINS` = `https://<hostname>.onrender.com`
   - email SMTP variables (optional at first; empty = emails skipped)
5. First deploy runs `build.sh`:
   ```
   pip install -r requirements.txt
   python manage.py collectstatic --noinput
   python manage.py migrate
   ```
6. Create the first manager account:
   ```
   python manage.py createsuperuser        # on Render Shell
   python manage.py shell -c "from apps.accounts.models import User; u=User.objects.get(email='...'); u.role='manager'; u.save()"
   ```
   (Or sign up as an employee, then use Django admin to change the role.)
7. Open the site. Sign up as employee, open a ticket. Log in as agent/manager
   to claim and resolve it.
8. To seed demo data in a test environment: `python manage.py seed_demo`.

## Post-deploy checks

- `https://<host>.onrender.com/healthz/` returns `{"status": "ok"}`.
- Sign up, create a ticket, claim it, resolve it, close it.
- Check Neon dashboard: tables exist.
- Cold start: first visit after 15 minutes is slow. That is expected.

## Local run

```
cd sahayak
python -m venv .venv
.venv/Scripts/activate          # Windows; source .venv/bin/activate on Linux/Mac
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Demo logins are printed by `seed_demo`.
