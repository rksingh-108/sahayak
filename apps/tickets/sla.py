"""SLA targets per priority. Change these numbers in one place."""
from datetime import timedelta

from .models import Priority

SLA_POLICIES = {
    Priority.HIGH: {"response": timedelta(hours=1), "resolution": timedelta(hours=4)},
    Priority.MEDIUM: {"response": timedelta(hours=4), "resolution": timedelta(hours=24)},
    Priority.LOW: {"response": timedelta(hours=8), "resolution": timedelta(hours=72)},
}


def deadlines_for(priority, start):
    """Return (first_response_due_at, resolution_due_at) measured in calendar hours."""
    policy = SLA_POLICIES.get(priority, SLA_POLICIES[Priority.MEDIUM])
    return start + policy["response"], start + policy["resolution"]


def resolution_window(priority):
    return SLA_POLICIES.get(priority, SLA_POLICIES[Priority.MEDIUM])["resolution"]
