# 02 — Requirements

## Roles

- **Employee**: signs up on the public page. Opens and views own tickets.
- **Agent**: created by the manager (or admin). Sees the agent queue.
- **Manager**: created by admin. Sees all tickets and reports.

Only employees can sign up themselves. This keeps the ticket queue safe.

## MVP features (Phase 1 — build now)

### Accounts
- Sign up with email, name, password (role = employee).
- Log in and log out.
- Role-based access on every page and action.

### Tickets
- Employee creates a ticket: title, description, category, priority.
- Category: Hardware, Software, Access, Network, HR/Admin, Other.
- Priority: High, Medium, Low.
- Ticket status workflow:

```
OPEN ──claim/assign──> ASSIGNED ──start──> IN_PROGRESS ──wait──> WAITING_USER
                          │                     │  ▲                 │
                          │                     │  └─────resume──────┤
                          │                     │                    │
                          │                  resolve               resolve
                          │                     ▼                    ▼
                          └──(unassign)──>   OPEN <──reopen──   RESOLVED ──confirm──> CLOSED
                                                                    └────reopen──────┘
```

- Agent claims an open ticket. Only one agent can claim a ticket.
- Manager can assign an open/assigned ticket to any agent.
- Agent marks progress: start, wait for user, resume, resolve, unassign.
- Employee confirms the fix: resolved ticket becomes closed.
- Employee or manager can reopen a resolved or closed ticket.
- Ticket history records every change: who, when, what.
- Comments: public reply (employee sees it) and internal note (agents/managers only).
- Ticket list with filters: status, priority, category, assigned to me, text search.

### SLA (service level agreement)
- Deadline set when a ticket is created, based on priority:

| Priority | First response target | Resolution target |
|---|---|---|
| High | 1 hour | 4 hours |
| Medium | 4 hours | 24 hours |
| Low | 8 hours | 72 hours |

- A ticket is **overdue** when its deadline has passed and it is not resolved/closed.
- First public reply or first status change by an agent counts as first response.

### Dashboard and reports (manager)
- Dashboard cards: open, overdue, unassigned, resolved today, average resolution time.
- Reports page: tickets by status, by category, by priority, by agent workload,
  average resolution time in hours, overdue list, tickets per day (last 14 days).

### Admin
- Django admin for users and tickets. Useful to create agents and managers.

### Other
- Email alerts on assign and resolve (SMTP settings from environment; in
  development emails print to the console).
- Health check endpoint `/healthz/` for the hosting platform.

## Future features (not in MVP)

- Knowledge base from solved tickets.
- Attachments (photos, screenshots). Needs file storage.
- Asset inventory (laptops, monitors, warranty dates).
- Email verification and password reset (needs email provider).
- Multi-company (tenants) with separate data per company.
- WhatsApp / Teams / Slack notifications.
- CSV export of reports.
