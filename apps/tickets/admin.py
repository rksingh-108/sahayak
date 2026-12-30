from django.contrib import admin

from .models import Ticket, TicketComment, TicketEvent


class TicketCommentInline(admin.TabularInline):
    model = TicketComment
    extra = 0
    readonly_fields = ("created_at",)


class TicketEventInline(admin.TabularInline):
    model = TicketEvent
    extra = 0
    readonly_fields = ("created_at",)
    can_delete = False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "status", "priority", "category", "created_by", "assignee", "created_at", "resolution_due_at")
    list_filter = ("status", "priority", "category")
    search_fields = ("title", "description", "created_by__email", "assignee__email")
    readonly_fields = ("created_at", "updated_at", "first_response_at", "resolved_at", "closed_at")
    inlines = [TicketCommentInline, TicketEventInline]


@admin.register(TicketEvent)
class TicketEventAdmin(admin.ModelAdmin):
    list_display = ("ticket", "kind", "actor", "from_value", "to_value", "created_at")
    list_filter = ("kind",)
