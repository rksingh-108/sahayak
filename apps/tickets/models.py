from django.conf import settings
from django.db import models
from django.utils import timezone


class Category(models.TextChoices):
    HARDWARE = "hardware", "Hardware"
    SOFTWARE = "software", "Software"
    ACCESS = "access", "Access / Accounts"
    NETWORK = "network", "Network / Wifi"
    HR_ADMIN = "hr_admin", "HR / Admin"
    OTHER = "other", "Other"


class Priority(models.TextChoices):
    HIGH = "high", "High"
    MEDIUM = "medium", "Medium"
    LOW = "low", "Low"


class Status(models.TextChoices):
    OPEN = "open", "Open"
    ASSIGNED = "assigned", "Assigned"
    IN_PROGRESS = "in_progress", "In progress"
    WAITING_USER = "waiting_user", "Waiting on user"
    RESOLVED = "resolved", "Resolved"
    CLOSED = "closed", "Closed"


ACTIVE_STATUSES = (
    Status.OPEN,
    Status.ASSIGNED,
    Status.IN_PROGRESS,
    Status.WAITING_USER,
)
DONE_STATUSES = (Status.RESOLVED, Status.CLOSED)


class TicketQuerySet(models.QuerySet):
    def active(self):
        return self.exclude(status__in=DONE_STATUSES)

    def overdue(self):
        return self.active().filter(resolution_due_at__lt=timezone.now())

    def visible_to(self, user):
        """Employees see only their own tickets. Agents and managers see all."""
        if user.is_support:
            return self
        return self.filter(created_by=user)


class Ticket(models.Model):
    title = models.CharField(max_length=140)
    description = models.TextField()
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.OTHER)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_tickets"
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
    )

    first_response_due_at = models.DateTimeField()
    resolution_due_at = models.DateTimeField()
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_tickets",
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TicketQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "priority"], name="ticket_status_priority_idx"),
            models.Index(fields=["assignee"], name="ticket_assignee_idx"),
            models.Index(fields=["created_by"], name="ticket_creator_idx"),
            models.Index(fields=["created_at"], name="ticket_created_at_idx"),
            models.Index(fields=["resolution_due_at"], name="ticket_due_at_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[s.value for s in Status]),
                name="ticket_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(priority__in=[p.value for p in Priority]),
                name="ticket_priority_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(category__in=[c.value for c in Category]),
                name="ticket_category_valid",
            ),
        ]

    def __str__(self):
        return f"{self.reference} — {self.title}"

    @property
    def reference(self):
        return f"TKT-{self.pk:06d}"

    @property
    def is_active(self):
        return self.status in ACTIVE_STATUSES

    @property
    def is_overdue(self):
        return self.is_active and self.resolution_due_at < timezone.now()

    @property
    def first_response_overdue(self):
        return (
            self.first_response_at is None
            and self.is_active
            and self.first_response_due_at < timezone.now()
        )

    @property
    def was_resolved_late(self):
        return bool(self.resolved_at and self.resolved_at > self.resolution_due_at)

    def is_visible_to(self, user):
        if not user.is_authenticated:
            return False
        return user.is_support or self.created_by_id == user.id

    def permissions(self, user):
        """What this user may do on this ticket right now. Views and templates use this."""
        support = user.is_support
        manager = user.is_manager
        is_assignee = self.assignee_id == user.id
        is_creator = self.created_by_id == user.id
        worker = support and (is_assignee or manager)

        return {
            "claim": user.can_claim and self.status == Status.OPEN and self.assignee_id is None,
            "assign": manager and self.status in (Status.OPEN, Status.ASSIGNED),
            "start": worker and self.status == Status.ASSIGNED,
            "wait": worker and self.status == Status.IN_PROGRESS,
            "resume": worker and self.status == Status.WAITING_USER,
            "resolve": worker and self.status in (Status.IN_PROGRESS, Status.WAITING_USER),
            "unassign": worker and self.status == Status.ASSIGNED,
            "close": (is_creator or manager) and self.status == Status.RESOLVED,
            "reopen": (is_creator or manager) and self.status in DONE_STATUSES,
            "priority": manager and self.status != Status.CLOSED,
            "comment_public": support or is_creator,
            "comment_internal": support,
        }


class TicketComment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ticket_comments"
    )
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        kind = "internal note" if self.is_internal else "reply"
        return f"{kind} on {self.ticket.reference} by {self.author.full_name}"


class TicketEvent(models.Model):
    class Kind(models.TextChoices):
        CREATED = "created", "Created"
        CLAIMED = "claimed", "Claimed"
        ASSIGNED = "assigned", "Assigned"
        STATUS_CHANGED = "status_changed", "Status changed"
        PRIORITY_CHANGED = "priority_changed", "Priority changed"
        COMMENTED = "commented", "Commented"
        REOPENED = "reopened", "Reopened"

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ticket_events"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    from_value = models.CharField(max_length=140, blank=True)
    to_value = models.CharField(max_length=140, blank=True)
    message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["ticket", "created_at"], name="event_ticket_time_idx")]

    def __str__(self):
        return f"{self.kind} on {self.ticket.reference}"
