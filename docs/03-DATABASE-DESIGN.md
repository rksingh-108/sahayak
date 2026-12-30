# 03 — Database Design

Database: PostgreSQL in production, SQLite in development. Django ORM creates
all tables through migrations. No SQL is written by hand for the schema.

## Tables

### accounts_user (custom user)
| Column | Type | Notes |
|---|---|---|
| id | bigint PK | |
| email | varchar unique | login name |
| full_name | varchar | display name |
| role | varchar(16) | `employee`, `agent`, `manager` |
| department | varchar(80) | optional, for employees |
| password | varchar | hashed by Django |
| is_active, is_staff, is_superuser | boolean | Django auth fields |
| date_joined, last_login | timestamp | Django auth fields |

### tickets_ticket
| Column | Type | Notes |
|---|---|---|
| id | bigint PK | shown as `TKT-000123` |
| title | varchar(140) | |
| description | text | |
| category | varchar(16) | hardware, software, access, network, hr_admin, other |
| priority | varchar(8) | high, medium, low |
| status | varchar(16) | open, assigned, in_progress, waiting_user, resolved, closed |
| created_by_id | FK → user | employee who opened it |
| assignee_id | FK → user, null | agent who owns it |
| first_response_due_at | timestamp | set at creation |
| resolution_due_at | timestamp | set at creation |
| first_response_at | timestamp, null | set on first agent action |
| resolved_at | timestamp, null | |
| resolved_by_id | FK → user, null | |
| closed_at | timestamp, null | |
| created_at, updated_at | timestamp | |

Indexes: `(status, priority)`, `assignee`, `created_by`, `created_at`,
`resolution_due_at` — the list filters and overdue query use them.

### tickets_ticketcomment
| Column | Type | Notes |
|---|---|---|
| id | bigint PK | |
| ticket_id | FK → ticket | `related_name="comments"` |
| author_id | FK → user | |
| body | text | |
| is_internal | boolean | true = only agents/managers see it |
| created_at | timestamp | |

### tickets_ticketevent (audit log)
| Column | Type | Notes |
|---|---|---|
| id | bigint PK | |
| ticket_id | FK → ticket | `related_name="events"` |
| actor_id | FK → user, null | null when system does it |
| kind | varchar(16) | created, claimed, assigned, status_changed, priority_changed, commented, reopened |
| from_value | varchar(140) | e.g. old status |
| to_value | varchar(140) | e.g. new status |
| message | varchar(255) | free text |
| created_at | timestamp | |

## Relations

```
user 1 ──── * ticket (created_by)
user 1 ──── * ticket (assignee, nullable)
ticket 1 ── * ticketcomment
ticket 1 ── * ticketevent
user 1 ──── * ticketcomment (author)
user 1 ──── * ticketevent (actor, nullable)
```

## SQL examples (used for reports)

Overdue open tickets:

```sql
SELECT t.id, t.title, t.priority, t.resolution_due_at
FROM tickets_ticket t
WHERE t.status NOT IN ('resolved', 'closed')
  AND t.resolution_due_at < NOW()
ORDER BY t.resolution_due_at;
```

Average resolution time in hours per agent:

```sql
SELECT u.full_name, COUNT(*) AS solved,
       AVG(EXTRACT(EPOCH FROM (t.resolved_at - t.created_at)) / 3600) AS avg_hours
FROM tickets_ticket t
JOIN accounts_user u ON u.id = t.resolved_by_id
WHERE t.resolved_at IS NOT NULL
GROUP BY u.full_name
ORDER BY avg_hours;
```

Note: tests use SQLite, production uses PostgreSQL. Keep queries in the Django
ORM so both work. `NOW()` above is PostgreSQL syntax; the ORM writes the right
SQL for each database.

## Data rules

- Check constraints keep `status`, `role`, `priority`, `category` values valid.
- Ticket status changes only through the service layer (`tickets/services.py`),
  inside a transaction, with a row lock on the ticket. This stops two agents
  from claiming the same ticket at the same time.
- Every status change writes one `TicketEvent` row in the same transaction.
