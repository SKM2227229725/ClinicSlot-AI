from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone

from clinic import automation, kipps_client, services, tasks
from clinic.models import Appointment, AutomationLog, Escalation, Stage

from .helpers import ClinicTestCase


class FollowUpTaskTests(ClinicTestCase):
    def make_appt(self, hours_ahead=20, created_hours_ago=5):
        p = services.get_or_create_patient("9811111111", "Ravi Kumar")
        appt, _ = services.book_appointment(p, self.doctor, self.slot)
        Appointment.objects.filter(pk=appt.pk).update(
            start_at=timezone.now() + timedelta(hours=hours_ahead),
            end_at=timezone.now() + timedelta(hours=hours_ahead, minutes=20),
            created_at=timezone.now() - timedelta(hours=created_hours_ago))
        return Appointment.objects.get(pk=appt.pk)

    def test_reminder_sent_once(self):
        a = self.make_appt()
        # Kipps not configured => the reminder is SKIPPED (honest), and the claim is released for retry
        tasks.send_due_reminders()
        self.assertTrue(AutomationLog.objects.filter(kind="REMINDER", result="SKIPPED").exists())
        a.refresh_from_db()
        self.assertIsNone(a.reminder_sent_at)

    @override_settings(KIPPS_WHATSAPP_AGENT_UUID="wa-agent-1")
    @patch("clinic.kipps_client.configured", return_value=True)
    @patch("clinic.kipps_client._request", return_value={"ok": True})
    def test_reminder_goes_out_once_when_kipps_configured(self, req, _):
        a = self.make_appt()
        self.assertEqual(tasks.send_due_reminders(), 1)
        self.assertEqual(tasks.send_due_reminders(), 0)  # second run does nothing
        self.assertEqual(req.call_count, 1)
        path = req.call_args.args[1]
        body = req.call_args.kwargs["json"]
        self.assertEqual(path, kipps_client.SEND_TEMPLATE)
        self.assertEqual(body["to"], "919811111111")
        self.assertEqual(body["template_name"], "clinicslot_reminder")
        a.refresh_from_db()
        self.assertIsNotNone(a.reminder_sent_at)

    def test_fresh_booking_gets_no_reminder(self):
        self.make_appt(created_hours_ago=0)
        tasks.send_due_reminders()
        self.assertFalse(AutomationLog.objects.filter(kind="REMINDER").exists())

    def test_no_show_marks_and_rebooks(self):
        a = self.make_appt()
        Appointment.objects.filter(pk=a.pk).update(start_at=timezone.now() - timedelta(hours=3), end_at=timezone.now() - timedelta(hours=2))
        with self.commits():
            self.assertEqual(tasks.mark_no_shows(), 1)
        a.refresh_from_db(); a.patient.refresh_from_db()
        self.assertEqual(a.status, "NO_SHOW")
        self.assertEqual(a.patient.stage, Stage.FOLLOW_UP)
        self.assertTrue(AutomationLog.objects.filter(kind="NO_SHOW_REBOOK").exists())

    def test_unconfirmed_after_reminder_escalates_once(self):
        a = self.make_appt()
        Appointment.objects.filter(pk=a.pk).update(reminder_sent_at=timezone.now() - timedelta(hours=7))
        with self.commits():
            self.assertEqual(tasks.escalate_unconfirmed(), 1)
            self.assertEqual(tasks.escalate_unconfirmed(), 0)
        self.assertEqual(Escalation.objects.filter(reason="NO_RESPONSE").count(), 1)
        self.assertTrue(AutomationLog.objects.filter(kind="ESCALATION").exists())

    @patch("clinic.kipps_client.configured", return_value=True)
    @patch("clinic.kipps_client._request")
    def test_stage_change_is_pushed_to_kipps_contacts(self, req, _):
        req.side_effect = lambda method, path, **kw: {"results": []} if method == "GET" else {"id": "c-1"}
        p = services.get_or_create_patient("9811111111", "Ravi Kumar")
        with self.commits():
            services.book_appointment(p, self.doctor, self.slot)
        post = [c for c in req.call_args_list if c.args[0] == "POST" and c.args[1] == kipps_client.CONTACTS]
        self.assertTrue(post, "contact should be created in Kipps")
        body = post[-1].kwargs["json"]
        self.assertEqual(body["phone_number"], "919811111111")
        self.assertEqual(body["custom_fields"]["Stage"], "Appointment Booked")
        self.assertIn("clinicslot", body["tags"])
        p.refresh_from_db()
        self.assertEqual(p.kipps_contact_id, "c-1")

    @override_settings(KIPPS_BASE_URL="https://api.kipps.example", KIPPS_API_KEY="k", KIPPS_WHATSAPP_AGENT_UUID="")
    def test_whatsapp_skipped_when_agent_uuid_missing(self):
        p = services.get_or_create_patient("9811111112", "Neha")
        with patch("clinic.kipps_client.send_template") as send_mock:
            ok = automation.send_whatsapp("REMINDER", p, p.phone, "reminder", ["Neha", "Anita", "Tomorrow"])
        self.assertFalse(ok)
        send_mock.assert_not_called()
        entry = AutomationLog.objects.filter(kind="REMINDER", patient=p).latest("created_at")
        self.assertEqual(entry.result, "SKIPPED")
        self.assertEqual(entry.detail.get("reason"), "WhatsApp channel not connected")
