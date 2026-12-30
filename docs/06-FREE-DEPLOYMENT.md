# 06 — Free Deployment (zero cost)

Status: **deployed and live** at https://sahayak-3s3p.onrender.com
Total running cost: **₹0**. No card is used.

Free limits change. Check each provider's pricing page before signup.

## What is running where

| Piece | Free service used | Notes |
|---|---|---|
| Web app | Render — Free Web Service (`sahayak`, Oregon) | Sleeps after 15 min without traffic |
| Database | Neon — Free plan (project `sahayak`, Singapore) | Production PostgreSQL |
| Email | Brevo — Free plan SMTP (setup steps below) | Optional. Empty = alerts skipped |
| Code | GitHub public repo `rksingh-108/sahayak` | Deployed through a Blueprint |
| Domain | `sahayak-3s3p.onrender.com` | Free subdomain; custom domain comes later |

Local machine: Python venv + SQLite. No Docker, no paid tools.

## Real setup that was done

1. **GitHub**: `sahayak/` was made its own git repo and pushed to
   `https://github.com/rksingh-108/sahayak` (public). Secrets stay out of git.
2. **Neon**: signed up, created project `sahayak` in **AWS Asia Pacific 1
   (Singapore)**, Postgres only. Copied the pooled connection string
   (`postgresql://...?sslmode=require`).
3. **Render**: **New → Blueprint → Public Git Repository** → pasted
   `https://github.com/rksingh-108/sahayak`. Render read `render.yaml` and
   created the free web service `sahayak`.
4. **Environment variables** set on Render at Blueprint creation:

   | Variable | Value used |
   |---|---|
   | `DATABASE_URL` | Neon pooled connection string |
   | `ALLOWED_HOSTS` | `.onrender.com` (covers any `*.onrender.com` subdomain) |
   | `CSRF_TRUSTED_ORIGINS` | `https://*.onrender.com` |
   | `EMAIL_*`, `DEFAULT_FROM_EMAIL` | empty for now (alerts skipped) |

   Other variables come from `render.yaml`: `DEBUG=False`,
   `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY` generated,
   `TIME_ZONE=Asia/Kolkata`, `PYTHON_VERSION=3.13.5`.

   Tighten later: after the URL is fixed, set `ALLOWED_HOSTS` to
   `sahayak-3s3p.onrender.com` and `CSRF_TRUSTED_ORIGINS` to
   `https://sahayak-3s3p.onrender.com`.
5. **Build**: `build.sh` runs on each deploy:
   ```
   pip install -r requirements.txt
   python manage.py collectstatic --noinput
   python manage.py migrate --noinput
   ```
6. **First manager**: signed up once on the live site as an employee, then
   changed that user to `role=manager`, `is_staff=True`, `is_superuser=True`
   (ran locally against the Neon `DATABASE_URL`, because Shell is paid on
   Render — see below). The same change can be done in **Django admin**.
7. **Smoke test on live**: signup, open ticket, assign, comment, resolve,
   close, reports page, admin page, `/healthz/` — all checked.

## Important: public-repo deploy = manual deploy only

Render's GitHub account connection only had access to another repo
(`workpilot-ai`). So Sahayak was deployed with a **Public Git Repository URL**,
not a connected repo.

Result: **a git push does not auto-deploy.** After every push:

1. Open Render → service `sahayak` → **Manual Deploy → Deploy latest commit**.
2. Wait for "Deploy succeeded" (about 1 minute).

To get auto-deploy later: in Render GitHub settings grant access to
`rksingh-108/sahayak`, then switch the Blueprint source to Connected.

## Free limits to expect

- Render free web service sleeps after **15 minutes** with no traffic. The next
  request is slow (about 30–50 seconds). First visit of the day can feel slow.
- Render free plan: **750 instance-hours** per month, and **no Shell access**.
  That is why admin changes are done from a local machine or Django admin.
- Neon free plan: about 0.5 GB storage and a monthly compute limit. The
  database sleeps when idle and wakes on the next query.
- Brevo free plan: about 300 emails per day.
- SQLite on Render is **not** used in production because the disk is temporary.

> Check current numbers at signup: render.com/pricing, neon.com/pricing,
> brevo.com/pricing. If a limit changes, update this file and `render.yaml`.

## Enable email alerts (Brevo free SMTP)

1. Sign up at brevo.com (free plan).
2. **Transactional → SMTP & API → SMTP** tab. Note the server
   (`smtp-relay.brevo.com`), port `587`, login and SMTP key.
3. **Senders** → verify your sender email (Brevo sends a confirmation link).
4. In Render → `sahayak` → **Environment**, set:
   - `EMAIL_HOST` = `smtp-relay.brevo.com`
   - `EMAIL_PORT` = `587` (already set)
   - `EMAIL_HOST_USER` = Brevo SMTP login
   - `EMAIL_HOST_PASSWORD` = Brevo SMTP key
   - `EMAIL_USE_TLS` = `True` (already set)
   - `DEFAULT_FROM_EMAIL` = `Sahayak <verified-sender@yourdomain>`
5. Save. Render restarts the service. Then claim/resolve a ticket and check
   the email arrives. If a variable is empty, emails are skipped silently.

## Common tasks on the live database

Free Render has no Shell. Run admin commands from your local machine with the
Neon `DATABASE_URL` in the environment:

```bash
set DATABASE_URL=postgresql://...        # PowerShell: $env:DATABASE_URL="..."
set DJANGO_SETTINGS_MODULE=config.settings.prod
set ALLOWED_HOSTS=sahayak-3s3p.onrender.com
set SECRET_KEY=any-long-random-string-for-this-command
python manage.py shell -c "from apps.accounts.models import User; u=User.objects.get(email='person@example.com'); u.role='agent'; u.save(); print(u.email, u.role)"
```

Create a new user (agent or manager) the same way with
`User.objects.create_user(...)`, or use Django admin:
`https://sahayak-3s3p.onrender.com/admin/`.

Useful commands:
- `python manage.py migrate --noinput` — apply new migrations.
- `python manage.py dbshell` — needs a local `psql` client; optional.
- Backup: Neon dashboard keeps history; for a manual dump use
  `pg_dump "$DATABASE_URL" > backup.sql` if `pg_dump` is installed.

## Post-deploy checks

- `https://sahayak-3s3p.onrender.com/healthz/` returns `{"status": "ok"}`.
- Sign up, create a ticket, claim it, resolve it, close it.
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
