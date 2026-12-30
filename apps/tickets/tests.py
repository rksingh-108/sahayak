from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User

from . import services
from .models import Priority, Status, Ticket, TicketEvent
from .services import TicketError


class SahayakTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = User.objects.create_user(
            email="emp@test.com", password="Test@12345", full_name="Emp One", role=User.Role.EMPLOYEE
        )
        cls.other_employee = User.objects.create_user(
            email="emp2@test.com", password="Test@12345", full_name="Emp Two", role=User.Role.EMPLOYEE
        )
        cls.agent = User.objects.create_user(
            email="agent@test.com", password="Test@12345", full_name="Agent One", role=User.Role.AGENT
        )
        cls.agent2 = User.objects.create_user(
            email="agent2@test.com", password="Test@12345", full_name="Agent Two", role=User.Role.AGENT
        )
        cls.manager = User.objects.create_superuser(email="manager@test.com", password="Test@12345")

    def make_ticket(self, **overrides):
        data = {
            "created_by": self.employee,
            "title": "Laptop does not start",
            "description": "Black screen after update.",
            "category": "hardware",
            "priority": Priority.HIGH,
        }
        data.update(overrides)
        return services.create_ticket(**data)


class TicketWorkflowTests(SahayakTestBase):
    def test_create_ticket_sets_sla_deadlines(self):
        before = timezone.now()
        ticket = self.make_ticket(priority=Priority.HIGH)
        self.assertEqual(ticket.status, Status.OPEN)
        self.assertIsNone(ticket.assignee)
        self.assertGreaterEqual(ticket.resolution_due_at, before + timedelta(hours=4))
        self.assertLessEqual(ticket.first_response_due_at, ticket.resolution_due_at)
        self.assertEqual(ticket.events.filter(kind=TicketEvent.Kind.CREATED).count(), 1)

    def test_claim_is_exclusive(self):
        ticket = self.make_ticket()
        services.claim_ticket(ticket.pk, self.agent)
        with self.assertRaises(TicketError):
            services.claim_ticket(ticket.pk, self.agent2)
        ticket.refresh_from_db()
        self.assertEqual(ticket.assignee, self.agent)
        self.assertEqual(ticket.status, Status.ASSIGNED)
        self.assertIsNotNone(ticket.first_response_at)

    def test_only_agents_can_claim(self):
        ticket = self.make_ticket()
        with self.assertRaises(TicketError):
            services.claim_ticket(ticket.pk, self.employee)
        with self.assertRaises(TicketError):
            services.claim_ticket(ticket.pk, self.manager)

    def test_full_lifecycle_and_audit_events(self):
        ticket = self.make_ticket()
        services.claim_ticket(ticket.pk, self.agent)
        services.start_work(ticket.pk, self.agent)
        services.resolve_ticket(ticket.pk, self.agent)
        services.close_ticket(ticket.pk, self.employee)

        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Status.CLOSED)
        self.assertEqual(ticket.resolved_by, self.agent)
        self.assertIsNotNone(ticket.resolved_at)
        self.assertIsNotNone(ticket.closed_at)

        kinds = list(ticket.events.values_list("kind", flat=True))
        self.assertEqual(
            kinds,
            [
                TicketEvent.Kind.CREATED,
                TicketEvent.Kind.CLAIMED,
                TicketEvent.Kind.STATUS_CHANGED,
                TicketEvent.Kind.STATUS_CHANGED,
                TicketEvent.Kind.STATUS_CHANGED,
            ],
        )

    def test_invalid_transition_is_rejected(self):
        ticket = self.make_ticket()
        with self.assertRaises(TicketError):
            services.start_work(ticket.pk, self.agent)  # not assigned yet
        services.claim_ticket(ticket.pk, self.agent)
        with self.assertRaises(TicketError):
            services.resolve_ticket(ticket.pk, self.agent)  # not started yet
        # Another agent cannot work on someone else's ticket.
        services.start_work(ticket.pk, self.agent)
        with self.assertRaises(TicketError):
            services.resolve_ticket(ticket.pk, self.agent2)

    def test_other_employee_cannot_close_ticket(self):
        ticket = self.make_ticket()
        services.claim_ticket(ticket.pk, self.agent)
        services.start_work(ticket.pk, self.agent)
        services.resolve_ticket(ticket.pk, self.agent)
        with self.assertRaises(TicketError):
            services.close_ticket(ticket.pk, self.other_employee)
        services.close_ticket(ticket.pk, self.employee)
        self.assertEqual(Ticket.objects.get(pk=ticket.pk).status, Status.CLOSED)

    def test_reopen_resets_assignee_and_deadline(self):
        ticket = self.make_ticket(priority=Priority.LOW)
        services.claim_ticket(ticket.pk, self.agent)
        services.start_work(ticket.pk, self.agent)
        services.resolve_ticket(ticket.pk, self.agent)
        services.close_ticket(ticket.pk, self.employee)

        services.reopen_ticket(ticket.pk, self.employee)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Status.OPEN)
        self.assertIsNone(ticket.assignee)
        self.assertIsNone(ticket.resolved_at)
        self.assertIsNone(ticket.closed_at)
        self.assertGreater(ticket.resolution_due_at, timezone.now())
        self.assertTrue(ticket.events.filter(kind=TicketEvent.Kind.REOPENED).exists())

    def test_overdue_flag(self):
        ticket = self.make_ticket()
        Ticket.objects.filter(pk=ticket.pk).update(resolution_due_at=timezone.now() - timedelta(minutes=1))
        ticket.refresh_from_db()
        self.assertTrue(ticket.is_overdue)
        self.assertIn(ticket, Ticket.objects.overdue())

        services.claim_ticket(ticket.pk, self.agent)
        services.start_work(ticket.pk, self.agent)
        services.resolve_ticket(ticket.pk, self.agent)
        ticket.refresh_from_db()
        self.assertFalse(ticket.is_overdue)
        self.assertNotIn(ticket, Ticket.objects.overdue())

    def test_manager_can_assign_and_change_priority(self):
        ticket = self.make_ticket(priority=Priority.LOW)
        services.assign_ticket(ticket.pk, self.manager, self.agent2)
        ticket.refresh_from_db()
        self.assertEqual(ticket.assignee, self.agent2)
        self.assertEqual(ticket.status, Status.ASSIGNED)

        services.change_priority(ticket.pk, self.manager, Priority.HIGH)
        with self.assertRaises(TicketError):
            services.change_priority(ticket.pk, self.agent, Priority.HIGH)
        self.assertEqual(Ticket.objects.get(pk=ticket.pk).priority, Priority.HIGH)

    def test_internal_note_does_not_count_as_first_response(self):
        ticket = self.make_ticket()
        services.add_comment(ticket.pk, self.agent, "Checking logs", is_internal=True)
        ticket.refresh_from_db()
        self.assertIsNone(ticket.first_response_at)
        services.add_comment(ticket.pk, self.agent, "We are looking into it.")
        ticket.refresh_from_db()
        self.assertIsNotNone(ticket.first_response_at)


class TicketViewTests(SahayakTestBase):
    def test_employee_sees_only_own_tickets(self):
        mine = self.make_ticket(title="Mine ticket")
        other = self.make_ticket(created_by=self.other_employee, title="Other ticket")

        self.client.force_login(self.employee)
        response = self.client.get(reverse("ticket_list"))
        self.assertContains(response, mine.title)
        self.assertNotContains(response, other.title)

        self.assertEqual(self.client.get(reverse("ticket_detail", args=[other.pk])).status_code, 403)

    def test_internal_notes_hidden_from_employee(self):
        ticket = self.make_ticket()
        services.claim_ticket(ticket.pk, self.agent)
        services.add_comment(ticket.pk, self.agent, "SECRET-INTERNAL-NOTE", is_internal=True)
        services.add_comment(ticket.pk, self.agent, "PUBLIC-REPLY-TEXT", is_internal=False)

        self.client.force_login(self.employee)
        response = self.client.get(reverse("ticket_detail", args=[ticket.pk]))
        self.assertNotContains(response, "SECRET-INTERNAL-NOTE")
        self.assertContains(response, "PUBLIC-REPLY-TEXT")

        self.client.force_login(self.agent)
        response = self.client.get(reverse("ticket_detail", args=[ticket.pk]))
        self.assertContains(response, "SECRET-INTERNAL-NOTE")

    def test_agent_can_claim_ticket_from_detail_page(self):
        ticket = self.make_ticket()
        self.client.force_login(self.agent)
        response = self.client.post(reverse("ticket_action", args=[ticket.pk, "claim"]))
        self.assertEqual(response.status_code, 302)
        ticket.refresh_from_db()
        self.assertEqual(ticket.assignee, self.agent)
        self.assertEqual(ticket.status, Status.ASSIGNED)

    def test_employee_cannot_claim_ticket(self):
        ticket = self.make_ticket()
        self.client.force_login(self.employee)
        response = self.client.post(reverse("ticket_action", args=[ticket.pk, "claim"]))
        self.assertEqual(response.status_code, 302)
        ticket.refresh_from_db()
        self.assertIsNone(ticket.assignee)
        self.assertEqual(ticket.status, Status.OPEN)

    def test_dashboards_and_reports_by_role(self):
        ticket = self.make_ticket()
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("reports")).status_code, 403)

        self.client.force_login(self.agent)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("reports")).status_code, 403)

        # Make the ticket overdue so it appears in the overdue list on the reports page.
        Ticket.objects.filter(pk=ticket.pk).update(resolution_due_at=timezone.now() - timedelta(hours=1))
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        response = self.client.get(reverse("reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, ticket.reference)

    def test_signup_creates_employee_account(self):
        response = self.client.post(
            reverse("signup"),
            {
                "full_name": "New Person",
                "email": "new.person@test.com",
                "department": "Support",
                "password1": "VeryStrong@12345",
                "password2": "VeryStrong@12345",
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email="new.person@test.com")
        self.assertEqual(user.role, User.Role.EMPLOYEE)
        self.assertTrue(user.check_password("VeryStrong@12345"))

    def test_health_check(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_pages_load_for_manager(self):
        ticket = self.make_ticket()
        services.claim_ticket(ticket.pk, self.agent)
        self.client.force_login(self.manager)
        for url in [
            reverse("ticket_list"),
            reverse("ticket_create"),
            reverse("ticket_detail", args=[ticket.pk]),
            reverse("reports"),
        ]:
            self.assertEqual(self.client.get(url).status_code, 200, msg=url)
