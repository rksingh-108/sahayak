# 01 — Project Purpose

## What is Sahayak?

Sahayak is an internal IT helpdesk. An employee with a problem (laptop, software,
VPN, password, wifi, HR request) opens a ticket. The IT support team claims the
ticket, talks to the employee and solves it. A manager sees reports: how many
tickets are open, which are late, and how long the team takes to resolve them.

## Why was it built?

Small IT companies, startups, colleges and labs often handle support requests on
WhatsApp, phone calls or a walk to the IT desk. Request details get lost.
Nobody knows who is working on what. Nobody knows how long a request took.
Sahayak fixes this with one shared queue and one record per request.

## Who uses it?

| Role | Who they are | What they do |
|---|---|---|
| **Employee** | Any staff member or student in the organisation | Opens tickets, replies, confirms the fix |
| **Agent** | IT support person or lab assistant | Claims tickets, replies, resolves them |
| **Manager** | IT team lead or administrator | Assigns tickets, sees reports, closes or reopens tickets |

## What makes it a good experience project?

- It works like real industry tools: ServiceNow, Freshdesk, Jira Service
  Management. The same ideas are inside: ticket workflow, roles, SLAs, audit log.
- It fits entry-level IT support and application support jobs in service companies.
- It has real users: first a college computer lab or IT desk. Later a small company.
- It teaches hard engineering points: safe concurrent ticket claiming, SLA
  deadlines, state transitions, and SQL reports.

## Goals

- A working MVP that real people can use through a browser.
- Zero running cost on free tiers. Only text data, no large files.
- Settings that are easy to change later, so the app can move to paid
  infrastructure without a rewrite.
- Honest docs: what works, what does not, and what costs money later.

## Non-goals (for now)

- Payment gateway or billing.
- Mobile app. The web pages work on a phone browser.
- Chat or live video.
- Complex asset management (laptop inventory comes later).
- Guaranteed uptime. Free hosting sleeps when idle.
