from datetime import timedelta

from django.utils import timezone

from clinic import services
from clinic.models import Appointment, Conversation, Escalation, SlotOffer, WebhookEvent

from .helpers import ClinicTestCase

H = {"HTTP_X_AGENT_KEY": "test-key"}


class AgentApiTests(ClinicTestCase):
    def call(self, name, payload, **extra):
        r = self.client.post(f"/api/agent/{name}", payload, content_type="application/json", **{**H, **extra})
        return r

    def test_requires_key(self):
        r = self.client.post("/api/agent/book_appointment", {}, content_type="application/json")
        self.assertEqual(r.status_code, 403)
        r = self.client.post("/api/agent/book_appointment", {}, content_type="application/json", HTTP_X_AGENT_KEY="wrong")
        self.assertEqual(r.status_code, 403)

    def test_book_with_exact_slot_start(self):
        r = self.call("book_appointment", {"phone": "9811111111", "name": "Ravi Kumar", "slot_start": self.slot.isoformat()})
        body = r.json()
        self.assertTrue(body["success"], body)
        self.assertEqual(body["code"], "BOOKED")
        self.assertEqual(Appointment.objects.count(), 1)
        self.assertTrue(Conversation.objects.filter(endpoint="book_appointment", success=True).exists())

    def test_hinglish_phrase_with_exact_time(self):
        r = self.call("book_appointment", {"phone": "9811111111", "date_phrase": self.day.strftime("%d/%m"), "time_phrase": "10:20"})
        self.assertTrue(r.json()["success"], r.json())

    def test_vague_phrase_returns_slots_and_books_nothing(self):
        r = self.call("book_appointment", {"phone": "9811111111", "date_phrase": self.day.strftime("%d/%m"), "time_phrase": "subah"})
        body = r.json()
        self.assertFalse(body["success"])
        self.assertEqual(body["code"], "NEED_SLOT_CHOICE")
        self.assertTrue(body["data"]["slots"])
        self.assertEqual(Appointment.objects.count(), 0)  # agent can never "invent" a booking

    def test_taken_slot_is_reported_as_failure(self):
        self.call("book_appointment", {"phone": "9811111111", "slot_start": self.slot.isoformat()})
        r = self.call("book_appointment", {"phone": "9822222222", "slot_start": self.slot.isoformat()})
        body = r.json()
        self.assertFalse(body["success"])
        self.assertEqual(body["code"], "SLOT_TAKEN")
        self.assertTrue(body["data"]["alternatives"])

    def test_idempotent_replay_returns_same_answer(self):
        payload = {"phone": "9811111111", "slot_start": self.slot.isoformat(), "idempotency_key": "abc"}
        r1 = self.call("book_appointment", payload).json()
        r2 = self.call("book_appointment", payload).json()
        self.assertEqual(r1, r2)
        self.assertEqual(Appointment.objects.count(), 1)
        self.assertEqual(WebhookEvent.objects.count(), 1)

    def test_cancel_other_patients_appointment_is_refused(self):
        a = services.get_or_create_patient("9811111111", "A")
        services.get_or_create_patient("9822222222", "B")
        appt, _ = services.book_appointment(a, self.doctor, self.slot)
        r = self.call("cancel_appointment", {"phone": "9822222222", "appointment_id": appt.id}).json()
        self.assertFalse(r["success"])
        appt.refresh_from_db()
        self.assertEqual(appt.status, "BOOKED")

    def test_full_recovery_flow_through_api(self):
        a = services.get_or_create_patient("9811111111", "A")
        appt, _ = services.book_appointment(a, self.doctor, self.slot)
        self.call("join_waitlist", {"phone": "9822222222", "name": "B", "date_phrase": self.day.strftime("%d/%m"), "part_of_day": "morning"})
        with self.commits():
            r = self.call("cancel_appointment", {"phone": "9811111111"}).json()
        self.assertEqual(r["code"], "CANCELLED")
        self.assertEqual(SlotOffer.objects.filter(status="OFFERED").count(), 1)
        acc = self.call("accept_slot_offer", {"phone": "9822222222"}).json()
        self.assertTrue(acc["success"], acc)
        self.assertEqual(Appointment.objects.filter(status="BOOKED", start_at=self.slot).count(), 1)

    def test_request_human_creates_escalation(self):
        with self.commits():
            r = self.call("request_human", {"phone": "9833333333", "reason": "emergency", "summary": "chest pain"}).json()
        self.assertTrue(r["success"])
        self.assertEqual(Escalation.objects.get().reason, "EMERGENCY")

    def test_available_slots_and_waitlist_hint(self):
        r = self.call("get_available_slots", {"phone": "9844444444", "date_phrase": self.day.strftime("%d/%m"), "time_phrase": "shaam"}).json()
        self.assertTrue(r["success"])
        self.assertTrue(r["data"]["doctors"][0]["slots"])
