from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncDay
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User

from . import services
from .forms import AssignForm, CommentForm, PriorityForm, TicketFilterForm, TicketForm
from .models import ACTIVE_STATUSES, Category, Priority, Status, Ticket

PAGE_SIZE = 15


def _avg_resolution_hours(queryset):
    """Average hours from creation to resolution. Database-agnostic (works on SQLite and PostgreSQL)."""
    rows = queryset.filter(resolved_at__isnull=False).values_list("created_at", "resolved_at")
    hours = [(resolved - created).total_seconds() / 3600 for created, resolved in rows]
    return round(sum(hours) / len(hours), 1) if hours else None


@login_required
def dashboard(request):
    user = request.user
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    base = Ticket.objects.visible_to(user)

    if user.is_manager:
        active = base.active()
        resolved_today = base.filter(resolved_at__gte=today_start).count()
        context = {
            "heading": "Helpdesk overview",
            "cards": [
                {"label": "Active tickets", "value": active.count(), "hint": "Open, assigned or in progress", "icon": "bi-ticket-detailed", "tone": "indigo"},
                {"label": "Overdue", "value": active.overdue().count(), "hint": "Past the resolution deadline", "icon": "bi-alarm", "tone": "red"},
                {"label": "Unassigned", "value": base.filter(status=Status.OPEN, assignee__isnull=True).count(), "hint": "Waiting in the queue", "icon": "bi-inbox", "tone": "amber"},
                {"label": "Resolved today", "value": resolved_today, "hint": "Marked resolved since midnight", "icon": "bi-check2-circle", "tone": "green"},
                {"label": "Avg resolution", "value": (f"{h}h" if (h := _avg_resolution_hours(base)) is not None else "—"), "hint": "Created to resolved, all time", "icon": "bi-speedometer2", "tone": "blue"},
            ],
            "tickets": active.select_related("created_by", "assignee")[:8],
            "list_title": "Active tickets",
            "empty_text": "No active tickets right now.",
        }
    elif user.role == User.Role.AGENT:
        mine = base.filter(assignee=user)
        context = {
            "heading": "My work",
            "cards": [
                {"label": "Open queue", "value": base.filter(status=Status.OPEN, assignee__isnull=True).count(), "hint": "Unassigned tickets you can claim", "icon": "bi-inbox", "tone": "slate"},
                {"label": "Assigned to me", "value": mine.filter(status=Status.ASSIGNED).count(), "hint": "Claimed, not started", "icon": "bi-person-check", "tone": "indigo"},
                {"label": "In progress", "value": mine.filter(status=Status.IN_PROGRESS).count(), "hint": "You are working on these", "icon": "bi-hourglass-split", "tone": "blue"},
                {"label": "Waiting on user", "value": mine.filter(status=Status.WAITING_USER).count(), "hint": "User reply needed", "icon": "bi-chat-dots", "tone": "amber"},
                {"label": "My overdue", "value": mine.active().filter(resolution_due_at__lt=now).count(), "hint": "Past deadline", "icon": "bi-alarm", "tone": "red"},
            ],
            "tickets": mine.active().select_related("created_by", "assignee").order_by("resolution_due_at"),
            "list_title": "My active tickets (earliest deadline first)",
            "empty_text": "Nothing assigned to you. Claim a ticket from the open queue.",
            "queue": base.filter(status=Status.OPEN, assignee__isnull=True).select_related("created_by")[:8],
        }
    else:
        my = base.filter(created_by=user)
        context = {
            "heading": "My tickets",
            "cards": [
                {"label": "Active", "value": my.active().count(), "hint": "Still being worked on", "icon": "bi-ticket-detailed", "tone": "indigo"},
                {"label": "Waiting for my confirmation", "value": my.filter(status=Status.RESOLVED).count(), "hint": "Confirm the fix or reopen", "icon": "bi-patch-check", "tone": "amber"},
                {"label": "Closed", "value": my.filter(status=Status.CLOSED).count(), "hint": "Done and confirmed", "icon": "bi-check2-circle", "tone": "green"},
                {"label": "Total", "value": my.count(), "hint": "All my tickets", "icon": "bi-collection", "tone": "blue"},
            ],
            "tickets": my.select_related("assignee")[:8],
            "list_title": "My recent tickets",
            "empty_text": "You have not opened any ticket yet.",
        }

    return render(request, "tickets/dashboard.html", context)


@login_required
def ticket_list(request):
    user = request.user
    qs = Ticket.objects.visible_to(user).select_related("created_by", "assignee")

    status = request.GET.get("status", "")
    priority = request.GET.get("priority", "")
    category = request.GET.get("category", "")
    scope = request.GET.get("scope", "")
    q = request.GET.get("q", "").strip()

    if status:
        qs = qs.filter(status=status)
    if priority:
        qs = qs.filter(priority=priority)
    if category:
        qs = qs.filter(category=category)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
    if scope == "mine":
        qs = qs.filter(assignee=user) if user.is_support else qs.filter(created_by=user)
    elif scope == "unassigned" and user.is_support:
        qs = qs.filter(status=Status.OPEN, assignee__isnull=True)
    elif scope == "overdue":
        qs = qs.overdue()

    paginator = Paginator(qs, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "tickets/ticket_list.html",
        {
            "page_obj": page_obj,
            "tickets": page_obj.object_list,
            "filter_form": TicketFilterForm(request.GET or None),
            "scope": scope,
            "querystring": params.urlencode(),
            "total": paginator.count,
            "status_choices": Status.choices,
            "priority_choices": Priority.choices,
            "category_choices": Category.choices,
        },
    )


@login_required
def ticket_create(request):
    form = TicketForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ticket = services.create_ticket(
            created_by=request.user,
            title=form.cleaned_data["title"],
            description=form.cleaned_data["description"],
            category=form.cleaned_data["category"],
            priority=form.cleaned_data["priority"],
        )
        messages.success(request, f"Ticket {ticket.reference} created. The support team will see it in the queue.")
        return redirect("ticket_detail", pk=ticket.pk)
    return render(request, "tickets/ticket_form.html", {"form": form})


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related("created_by", "assignee", "resolved_by"), pk=pk)
    if not ticket.is_visible_to(request.user):
        raise PermissionDenied

    user = request.user
    perms = ticket.permissions(user)
    comments = ticket.comments.select_related("author")
    if not user.is_support:
        comments = comments.filter(is_internal=False)

    context = {
        "ticket": ticket,
        "perms": perms,
        "comments": comments,
        "events": ticket.events.select_related("actor"),
        "comment_form": CommentForm(can_internal=perms["comment_internal"]),
        "assign_form": AssignForm(initial={"agent": ticket.assignee_id}) if perms["assign"] else None,
        "priority_form": PriorityForm(initial={"priority": ticket.priority}) if perms["priority"] else None,
    }
    return render(request, "tickets/ticket_detail.html", context)


@login_required
@require_POST
def ticket_action(request, pk, action):
    ticket = get_object_or_404(Ticket.objects.select_related("created_by", "assignee"), pk=pk)
    user = request.user
    if not ticket.is_visible_to(user):
        raise PermissionDenied

    perms = ticket.permissions(user)

    def need(key):
        if not perms.get(key):
            raise services.TicketError("You cannot do this action on this ticket right now.")

    success = "Ticket updated."
    try:
        if action == "claim":
            need("claim")
            services.claim_ticket(ticket.pk, user)
            success = f"You claimed {ticket.reference}."
        elif action == "assign":
            need("assign")
            form = AssignForm(request.POST)
            if not form.is_valid():
                raise services.TicketError("Choose an agent to assign this ticket.")
            agent = form.cleaned_data["agent"]
            services.assign_ticket(ticket.pk, user, agent)
            success = f"{ticket.reference} assigned to {agent.full_name}."
        elif action == "start":
            need("start")
            services.start_work(ticket.pk, user)
            success = "Work started."
        elif action == "wait":
            need("wait")
            services.wait_for_user(ticket.pk, user)
            success = "Ticket is now waiting on the user."
        elif action == "resume":
            need("resume")
            services.resume_work(ticket.pk, user)
            success = "Work resumed."
        elif action == "resolve":
            need("resolve")
            services.resolve_ticket(ticket.pk, user)
            success = "Ticket marked as resolved. The employee can confirm the fix."
        elif action == "unassign":
            need("unassign")
            services.unassign_ticket(ticket.pk, user)
            success = "Ticket returned to the open queue."
        elif action == "close":
            need("close")
            services.close_ticket(ticket.pk, user)
            success = "Ticket closed. Thank you for confirming."
        elif action == "reopen":
            need("reopen")
            services.reopen_ticket(ticket.pk, user)
            success = "Ticket reopened and sent back to the queue."
        elif action == "priority":
            need("priority")
            form = PriorityForm(request.POST)
            if not form.is_valid():
                raise services.TicketError("Choose a valid priority.")
            services.change_priority(ticket.pk, user, form.cleaned_data["priority"])
            success = "Priority updated."
        elif action == "comment":
            form = CommentForm(request.POST, can_internal=perms["comment_internal"])
            if not form.is_valid():
                raise services.TicketError("Comment cannot be empty.")
            is_internal = bool(form.cleaned_data.get("is_internal"))
            services.add_comment(ticket.pk, user, form.cleaned_data["body"], is_internal=is_internal)
            success = "Internal note added." if is_internal else "Reply added."
        else:
            raise services.TicketError("Unknown action.")
    except services.TicketError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, success)

    return redirect("ticket_detail", pk=ticket.pk)


@login_required
def reports(request):
    if not request.user.is_manager:
        raise PermissionDenied

    now = timezone.now()
    tickets = Ticket.objects.all()

    def grouped(field, choices):
        counts = dict(tickets.values_list(field).annotate(count=Count("id")))
        total = sum(counts.values()) or 1
        return [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
                "pct": round(counts.get(value, 0) * 100 / total),
            }
            for value, label in choices
        ]

    agents = (
        User.objects.filter(role=User.Role.AGENT)
        .annotate(
            active_count=Count(
                "assigned_tickets",
                filter=Q(assigned_tickets__status__in=ACTIVE_STATUSES),
            ),
            resolved_count=Count("resolved_tickets", filter=Q(resolved_tickets__resolved_at__isnull=False)),
        )
        .order_by("-active_count", "full_name")
    )

    since = (now - timedelta(days=13)).replace(hour=0, minute=0, second=0, microsecond=0)
    daily = list(
        tickets.filter(created_at__gte=since)
        .annotate(day=TruncDay("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )

    context = {
        "status_rows": grouped("status", Status.choices),
        "category_rows": grouped("category", Category.choices),
        "priority_rows": grouped("priority", Priority.choices),
        "agent_rows": agents,
        "overdue_tickets": tickets.overdue().select_related("created_by", "assignee")[:10],
        "overdue_count": tickets.overdue().count(),
        "daily_rows": daily,
        "avg_hours": _avg_resolution_hours(tickets),
        "resolved_total": tickets.filter(resolved_at__isnull=False).count(),
        "total_tickets": tickets.count(),
    }
    return render(request, "tickets/reports.html", context)
