from django import template

register = template.Library()

STATUS_CLASSES = {
    "open": "text-bg-secondary",
    "assigned": "text-bg-info",
    "in_progress": "text-bg-primary",
    "waiting_user": "text-bg-warning",
    "resolved": "text-bg-success",
    "closed": "text-bg-dark",
}
PRIORITY_CLASSES = {
    "high": "text-bg-danger",
    "medium": "text-bg-warning",
    "low": "text-bg-light border",
}
ROLE_CLASSES = {
    "employee": "text-bg-light border",
    "agent": "text-bg-info",
    "manager": "text-bg-dark",
}


@register.filter
def status_class(value):
    return STATUS_CLASSES.get(str(value), "text-bg-secondary")


@register.filter
def priority_class(value):
    return PRIORITY_CLASSES.get(str(value), "text-bg-secondary")


@register.filter
def role_class(value):
    return ROLE_CLASSES.get(str(value), "text-bg-secondary")
