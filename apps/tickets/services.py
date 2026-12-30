"""Business rules for tickets.

Views call these functions. Every state change runs in one transaction, locks the
ticket row, checks the rules, saves, and writes an audit event. Emails go out
after the transaction commits.
"""
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User

from . import sla
from .models import ACTIVE_STATUSES, Category, Priority, Status, Ticket, TicketComment, TicketEvent


class TicketError(Exception):
    """A ticket action is not allowed or the input is not valid."""


# --------------------------------------------------------------------------- helpers


def _log(ticket, actor, kind, from_value="", to_value="", message=""):
    TicketEvent.objects.create(
        ticket=ticket,
        actor=actor,
        kind=kind,
        from_value=str(from_value or ""),
        to_value=str(to_value or ""),
        message=message,
    )


def _locked(ticket_id):
    # Lock only the ticket row. Do not join nullable FKs here: PostgreSQL cannot
    # apply FOR UPDATE to the nullable side of an outer join.
    return Ticket.objects.select_for_update().get(pk=ticket_id)


def _send(subject, body, recipients):
    recipients = [r for r in recipients if r]
    if not recipients:
        return

    def _deliver():
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)
        except Exception:  # email must never break a ticket action
            pass

    transaction.on_commit(_deliver)


def _notify_assigned(ticket):
    if ticket.assignee:
        _send(
            f"[{ticket.reference}] Assigned to you: {ticket.title}",
            f"{ticket.assignee.full_name}, ticket {ticket.reference} is assigned to you.\n"
            f"Priority: {ticket.get_priority_display()}\nOpen: /tickets/{ticket.pk}/",
            [ticket.assignee.email],
        )


def _notify_creator(ticket, subject, body):
    _send(f"[{ticket.reference}] {subject}", f"{body}\n\nOpen: /tickets/{ticket.pk}/", [ticket.created_by.email])


def _require(condition, message):
    if not condition:
        raise TicketError(message)


def _is_worker(ticket, user, manager_ok=True):
    """The assignee can work on a ticket. A manager can work on any ticket."""
    return ticket.assignee_id == user.id or (manager_ok and user.is_manager)


# --------------------------------------------------------------------------- create / comment


def create_ticket(*, created_by, title, description, category, priority):
    title = (title or "").strip()
    description = (description or "").strip()
    _require(title, "Title is required.")
    _require(description, "Description is required.")
    _require(category in [c.value for c in Category], "Invalid category.")
    _require(priority in [p.value for p in Priority], "Invalid priority.")

    now = timezone.now()
    first_due, resolution_due = sla.deadlines_for(priority, now)
    with transaction.atomic():
        ticket = Ticket.objects.create(
            title=title,
            description=description,
            category=category,
            priority=priority,
            status=Status.OPEN,
            created_by=created_by,
            first_response_due_at=first_due,
            resolution_due_at=resolution_due,
        )
        _log(ticket, created_by, TicketEvent.Kind.CREATED, to_value=Status.OPEN, message="Ticket created")
    return ticket


def add_comment(ticket_id, author, body, is_internal=False):
    body = (body or "").strip()
    _require(body, "Comment cannot be empty.")
    _require(author.is_authenticated and author.is_active, "You must be logged in.")

    with transaction.atomic():
        ticket = _locked(ticket_id)
        allowed = author.is_support or ticket.created_by_id == author.id
        _require(allowed, "You cannot comment on this ticket.")
        if is_internal:
            _require(author.is_support, "Only support staff can add internal notes.")

        comment = TicketComment.objects.create(
            ticket=ticket, author=author, body=body, is_internal=bool(is_internal)
        )
        _log(
            ticket,
            author,
            TicketEvent.Kind.COMMENTED,
            message="Internal note added" if is_internal else "Public reply added",
        )

        # First public reply by support counts as first response.
        if not is_internal and author.is_support and ticket.first_response_at is None:
            ticket.first_response_at = timezone.now()
            ticket.save(update_fields=["first_response_at", "updated_at"])

        if not is_internal:
            if author.is_support and author.id != ticket.created_by_id:
                _notify_creator(
                    ticket,
                    "New reply on your ticket",
                    f"{author.full_name} replied:\n\n{body[:500]}",
                )
            elif not author.is_support and ticket.assignee:
                _send(
                    f"[{ticket.reference}] New reply from {author.full_name}",
                    f"{author.full_name} replied on {ticket.reference}:\n\n{body[:500]}",
                    [ticket.assignee.email],
                )
    return comment


# --------------------------------------------------------------------------- workflow


def claim_ticket(ticket_id, agent):
    """An agent takes an open, unassigned ticket. Safe when two agents click together."""
    _require(agent.can_claim, "Only support agents can claim tickets.")
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(
            ticket.status == Status.OPEN and ticket.assignee_id is None,
            "This ticket is already claimed or is not open.",
        )
        ticket.assignee = agent
        ticket.status = Status.ASSIGNED
        if ticket.first_response_at is None:
            ticket.first_response_at = timezone.now()
        ticket.save(update_fields=["assignee", "status", "first_response_at", "updated_at"])
        _log(
            ticket,
            agent,
            TicketEvent.Kind.CLAIMED,
            from_value=Status.OPEN,
            to_value=Status.ASSIGNED,
            message=f"Claimed by {agent.full_name}",
        )
        _notify_assigned(ticket)
    return ticket


def assign_ticket(ticket_id, manager, agent):
    """A manager gives an open or assigned ticket to an agent."""
    _require(manager.is_manager, "Only managers can assign tickets.")
    _require(agent is not None and agent.is_active, "Choose an active agent.")
    _require(agent.role in (User.Role.AGENT, User.Role.MANAGER), "Tickets can be assigned only to support agents.")
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status in (Status.OPEN, Status.ASSIGNED), "Only open or assigned tickets can be assigned.")
        old_assignee = ticket.assignee.full_name if ticket.assignee else "Unassigned"
        old_status = ticket.status
        ticket.assignee = agent
        ticket.status = Status.ASSIGNED
        if ticket.first_response_at is None:
            ticket.first_response_at = timezone.now()
        ticket.save(update_fields=["assignee", "status", "first_response_at", "updated_at"])
        _log(
            ticket,
            manager,
            TicketEvent.Kind.ASSIGNED,
            from_value=old_assignee,
            to_value=agent.full_name,
            message=f"Assigned to {agent.full_name} by {manager.full_name}",
        )
        if old_status != Status.ASSIGNED:
            _log(ticket, manager, TicketEvent.Kind.STATUS_CHANGED, from_value=old_status, to_value=Status.ASSIGNED)
        _notify_assigned(ticket)
    return ticket


def unassign_ticket(ticket_id, actor):
    """The assignee (or a manager) puts an assigned ticket back in the open queue."""
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status == Status.ASSIGNED, "Only assigned tickets can be unassigned.")
        _require(_is_worker(ticket, actor), "Only the assignee or a manager can unassign this ticket.")
        previous = ticket.assignee.full_name if ticket.assignee else ""
        ticket.assignee = None
        ticket.status = Status.OPEN
        ticket.save(update_fields=["assignee", "status", "updated_at"])
        _log(
            ticket,
            actor,
            TicketEvent.Kind.STATUS_CHANGED,
            from_value=Status.ASSIGNED,
            to_value=Status.OPEN,
            message=f"Unassigned from {previous}" if previous else "Unassigned",
        )
    return ticket


def start_work(ticket_id, actor):
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status == Status.ASSIGNED, "Only assigned tickets can be started.")
        _require(_is_worker(ticket, actor), "Only the assignee or a manager can start this ticket.")
        ticket.status = Status.IN_PROGRESS
        ticket.save(update_fields=["status", "updated_at"])
        _log(ticket, actor, TicketEvent.Kind.STATUS_CHANGED, from_value=Status.ASSIGNED, to_value=Status.IN_PROGRESS)
    return ticket


def wait_for_user(ticket_id, actor):
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status == Status.IN_PROGRESS, "Only tickets in progress can wait for the user.")
        _require(_is_worker(ticket, actor), "Only the assignee or a manager can change this ticket.")
        ticket.status = Status.WAITING_USER
        ticket.save(update_fields=["status", "updated_at"])
        _log(ticket, actor, TicketEvent.Kind.STATUS_CHANGED, from_value=Status.IN_PROGRESS, to_value=Status.WAITING_USER)
        _notify_creator(ticket, "We need more information", f"{actor.full_name} is waiting for your reply.")
    return ticket


def resume_work(ticket_id, actor):
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status == Status.WAITING_USER, "Only tickets waiting on the user can be resumed.")
        _require(_is_worker(ticket, actor), "Only the assignee or a manager can resume this ticket.")
        ticket.status = Status.IN_PROGRESS
        ticket.save(update_fields=["status", "updated_at"])
        _log(ticket, actor, TicketEvent.Kind.STATUS_CHANGED, from_value=Status.WAITING_USER, to_value=Status.IN_PROGRESS)
    return ticket


def resolve_ticket(ticket_id, actor):
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(
            ticket.status in (Status.IN_PROGRESS, Status.WAITING_USER),
            "Only tickets in progress or waiting on the user can be resolved.",
        )
        _require(_is_worker(ticket, actor), "Only the assignee or a manager can resolve this ticket.")
        now = timezone.now()
        old_status = ticket.status
        ticket.status = Status.RESOLVED
        ticket.resolved_at = now
        ticket.resolved_by = actor
        if ticket.first_response_at is None:
            ticket.first_response_at = now
        ticket.save(
            update_fields=["status", "resolved_at", "resolved_by", "first_response_at", "updated_at"]
        )
        _log(ticket, actor, TicketEvent.Kind.STATUS_CHANGED, from_value=old_status, to_value=Status.RESOLVED)
        _notify_creator(
            ticket,
            "Your ticket is resolved",
            f"{actor.full_name} marked this ticket as resolved. Please confirm the fix or reopen the ticket.",
        )
    return ticket


def close_ticket(ticket_id, actor):
    """The creator confirms the fix. A manager can also close a resolved ticket."""
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status == Status.RESOLVED, "Only resolved tickets can be closed.")
        _require(
            ticket.created_by_id == actor.id or actor.is_manager,
            "Only the ticket creator or a manager can close this ticket.",
        )
        ticket.status = Status.CLOSED
        ticket.closed_at = timezone.now()
        ticket.save(update_fields=["status", "closed_at", "updated_at"])
        _log(ticket, actor, TicketEvent.Kind.STATUS_CHANGED, from_value=Status.RESOLVED, to_value=Status.CLOSED)
    return ticket


def reopen_ticket(ticket_id, actor):
    """The creator or a manager reopens a resolved/closed ticket. A new SLA window starts."""
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status in (Status.RESOLVED, Status.CLOSED), "Only resolved or closed tickets can be reopened.")
        _require(
            ticket.created_by_id == actor.id or actor.is_manager,
            "Only the ticket creator or a manager can reopen this ticket.",
        )
        now = timezone.now()
        old_status = ticket.status
        previous_assignee = ticket.assignee
        ticket.status = Status.OPEN
        ticket.assignee = None
        ticket.resolved_at = None
        ticket.resolved_by = None
        ticket.closed_at = None
        ticket.resolution_due_at = now + sla.resolution_window(ticket.priority)
        ticket.save(
            update_fields=[
                "status",
                "assignee",
                "resolved_at",
                "resolved_by",
                "closed_at",
                "resolution_due_at",
                "updated_at",
            ]
        )
        _log(
            ticket,
            actor,
            TicketEvent.Kind.REOPENED,
            from_value=old_status,
            to_value=Status.OPEN,
            message="Reopened and returned to the queue",
        )
        if previous_assignee:
            _send(
                f"[{ticket.reference}] Reopened: {ticket.title}",
                f"Ticket {ticket.reference} was reopened by {actor.full_name} and is back in the queue.",
                [previous_assignee.email],
            )
    return ticket


def change_priority(ticket_id, manager, priority):
    _require(manager.is_manager, "Only managers can change priority.")
    _require(priority in [p.value for p in Priority], "Invalid priority.")
    with transaction.atomic():
        ticket = _locked(ticket_id)
        _require(ticket.status != Status.CLOSED, "Closed tickets cannot change priority.")
        if ticket.priority == priority:
            return ticket
        old = ticket.priority
        ticket.priority = priority
        ticket.save(update_fields=["priority", "updated_at"])
        _log(
            ticket,
            manager,
            TicketEvent.Kind.PRIORITY_CHANGED,
            from_value=old,
            to_value=priority,
            message=f"Priority changed from {old} to {priority}",
        )
    return ticket
