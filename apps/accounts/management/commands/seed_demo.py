from __future__ import annotations

from datetime import timedelta

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.tickets import services
from apps.tickets.models import Category, Priority, Ticket, Status


class Command(BaseCommand):
    help = "Create demo users and sample tickets. Safe to run again."

    def handle(self, *args, **options):
        users = self._ensure_users()
        created = self._ensure_tickets(users)
        self.stdout.write(self.style.SUCCESS("\nDemo accounts (email / password):"))
        self.stdout.write("  Manager : manager@sahayak.test / Manager@12345")
        self.stdout.write("  Agent   : rohan@sahayak.test   / Agent@12345")
        self.stdout.write("  Agent   : priya@sahayak.test   / Agent@12345")
        self.stdout.write("  Employee: asha@sahayak.test    / Employee@12345")
        self.stdout.write("  Employee: vikram@sahayak.test  / Employee@12345")
        if created:
            self.stdout.write(self.style.SUCCESS(f"\nCreated {created} demo tickets."))
        else:
            self.stdout.write("\nTickets already exist, so no new tickets were created.")

    def _ensure_users(self):
        def upsert(email, full_name, role, password, department="", staff=False):
            user, _ = User.objects.get_or_create(
                email=email,
                defaults={"full_name": full_name, "role": role, "department": department},
            )
            user.full_name = full_name
            user.role = role
            user.department = department
            user.is_staff = staff
            user.is_superuser = staff
            user.set_password(password)
            user.save()
            return user

        return {
            "manager": upsert("manager@sahayak.test", "Meera Nair", User.Role.MANAGER, "Manager@12345", "IT", staff=True),
            "rohan": upsert("rohan@sahayak.test", "Rohan Gupta", User.Role.AGENT, "Agent@12345", "IT Support"),
            "priya": upsert("priya@sahayak.test", "Priya Desai", User.Role.AGENT, "Agent@12345", "IT Support"),
            "asha": upsert("asha@sahayak.test", "Asha Verma", User.Role.EMPLOYEE, "Employee@12345", "Accounts"),
            "vikram": upsert("vikram@sahayak.test", "Vikram Singh", User.Role.EMPLOYEE, "Employee@12345", "Sales"),
        }

    def _backdate(self, ticket, hours):
        """Move all timestamps of a ticket back by the same amount, so durations stay correct."""
        delta = timedelta(hours=hours)
        fields = {
            "created_at": ticket.created_at - delta,
            "first_response_due_at": ticket.first_response_due_at - delta,
            "resolution_due_at": ticket.resolution_due_at - delta,
        }
        if ticket.first_response_at:
            fields["first_response_at"] = ticket.first_response_at - delta
        if ticket.resolved_at:
            fields["resolved_at"] = ticket.resolved_at - delta
        if ticket.closed_at:
            fields["closed_at"] = ticket.closed_at - delta
        Ticket.objects.filter(pk=ticket.pk).update(**fields)

    def _finish_at(self, ticket, resolved_after_hours, closed_after_resolved_hours=None):
        """Give a demo ticket a realistic resolution time measured from its creation."""
        resolved_at = ticket.created_at + timedelta(hours=resolved_after_hours)
        fields = {"resolved_at": resolved_at}
        if closed_after_resolved_hours is not None:
            fields["closed_at"] = resolved_at + timedelta(hours=closed_after_resolved_hours)
        Ticket.objects.filter(pk=ticket.pk).update(**fields)

    def _ensure_tickets(self, u):
        if Ticket.objects.exists():
            return 0
        count = 0

        # 1. High priority, in progress, assigned to Rohan.
        t = services.create_ticket(created_by=u["asha"], title="Laptop does not start after Windows update", description="After yesterday's update the laptop shows a black screen. Tried restarting twice.", category=Category.HARDWARE, priority=Priority.HIGH)
        services.claim_ticket(t.pk, u["rohan"])
        services.start_work(t.pk, u["rohan"])
        services.add_comment(t.pk, u["rohan"], "Checked the disk. Running a repair now, will update in 30 minutes.", is_internal=True)
        services.add_comment(t.pk, u["rohan"], "I am running a startup repair on your laptop. Please use the spare machine on the 2nd floor for now.")
        self._backdate(Ticket.objects.get(pk=t.pk), 3)
        count += 1

        # 2. Unassigned open ticket.
        services.create_ticket(created_by=u["asha"], title="VPN not connecting from home", description="VPN client shows error 691 when I try to connect from home wifi.", category=Category.NETWORK, priority=Priority.MEDIUM)
        count += 1

        # 3. Resolved, waiting for employee confirmation.
        t = services.create_ticket(created_by=u["vikram"], title="Need access to CRM reports", description="Please give me view access to the sales reports dashboard in the CRM.", category=Category.ACCESS, priority=Priority.LOW)
        services.claim_ticket(t.pk, u["priya"])
        services.start_work(t.pk, u["priya"])
        services.add_comment(t.pk, u["priya"], "Access granted. Please log out and log in again to see the Reports menu.")
        services.resolve_ticket(t.pk, u["priya"])
        self._finish_at(Ticket.objects.get(pk=t.pk), resolved_after_hours=2)
        self._backdate(Ticket.objects.get(pk=t.pk), 20)
        count += 1

        # 4. Closed ticket (employee confirmed the fix).
        t = services.create_ticket(created_by=u["vikram"], title="Printer on 2nd floor is jammed", description="Paper jam error on the big printer near the pantry.", category=Category.HARDWARE, priority=Priority.MEDIUM)
        services.claim_ticket(t.pk, u["rohan"])
        services.start_work(t.pk, u["rohan"])
        services.resolve_ticket(t.pk, u["rohan"])
        services.close_ticket(t.pk, u["vikram"])
        self._finish_at(Ticket.objects.get(pk=t.pk), resolved_after_hours=5, closed_after_resolved_hours=1)
        self._backdate(Ticket.objects.get(pk=t.pk), 52)
        count += 1

        # 5. Old open ticket that is now overdue.
        services.create_ticket(created_by=u["asha"], title="Outlook password reset", description="I am locked out of Outlook after too many wrong password attempts.", category=Category.SOFTWARE, priority=Priority.HIGH)
        count += 1

        # 6. Waiting on user.
        t = services.create_ticket(created_by=u["vikram"], title="New employee laptop request", description="New joiner starts next week. Needs a laptop with design software installed.", category=Category.HR_ADMIN, priority=Priority.MEDIUM)
        services.claim_ticket(t.pk, u["priya"])
        services.start_work(t.pk, u["priya"])
        services.add_comment(t.pk, u["priya"], "Sure. Please share the new joiner's start date and required software list.")
        services.wait_for_user(t.pk, u["priya"])
        self._backdate(Ticket.objects.get(pk=t.pk), 8)
        count += 1

        # Backdate ticket 2 and 5 (open ones) so the reports look real.
        for title_hint, hours in (("VPN not connecting", 6), ("Outlook password reset", 30)):
            obj = Ticket.objects.filter(title__startswith=title_hint).first()
            if obj:
                self._backdate(obj, hours)
        return count
