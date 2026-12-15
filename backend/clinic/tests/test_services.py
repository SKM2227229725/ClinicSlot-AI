from datetime import timedelta
from unittest import skipUnless

from django.db import connection
from django.utils import timezone

from clinic import services
from clinic.models import Appointment, AutomationLog, Patient, SlotOffer, Stage, WaitlistEntry
from clinic.services import BookingError

from .helpers import ClinicTestCase, ClinicTransactionTestCase


class BookingTests(ClinicTestCase):
    def patient(self, n, name="P"):
        return services.get_or_create_patient(f"98000000{n:02d}", f"{name}{n}")

    def test_book_sets_stage_and_logs_confirmation(self):
        p = self.patient(1)
        with self.commits():
            appt, created = services.book_appointment(p, self.doctor, self.slot)
        self.assertTrue(created)
        p.refresh_from_db()
        self.assertEqual(p.stage, Stage.BOOKED)
        self.assertTrue(AutomationLog.objects.filter(kind="BOOKING_CONFIRMATION", patient=p).exists())

    def test_second_patient_cannot_take_same_slot(self):
        a, b = self.patient(1), self.patient(2)
        services.book_appointment(a, self.doctor, self.slot)
        with self.assertRaises(BookingError) as ctx:
            services.book_appointment(b, self.doctor, self.slot)
        self.assertEqual(ctx.exception.code, "SLOT_TAKEN")
        self.assertTrue(ctx.exception.alternatives)  # next free slots are offered
        self.assertEqual(Appointment.objects.filter(status="BOOKED", start_at=self.slot).count(), 1)

    def test_idempotency_key_prevents_duplicates(self):
        p = self.patient(1)
        a1, c1 = services.book_appointment(p, self.doctor, self.slot, idempotency_key="k1")
        a2, c2 = services.book_appointment(p, self.doctor, self.slot, idempotency_key="k1")
        self.assertEqual(a1.id, a2.id)
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_off_grid_and_past_slots_rejected(self):
        p = self.patient(1)
        with self.assertRaises(BookingError) as c1:
            services.book_appointment(p, self.doctor, self.slot + timedelta(minutes=7))
        self.assertEqual(c1.exception.code, "NOT_A_SLOT")
        with self.assertRaises(BookingError) as c2:
            services.book_appointment(p, self.doctor, self.slot - timedelta(days=30))
        self.assertIn(c2.exception.code, ("PAST_SLOT", "NOT_A_SLOT"))

    def test_cancel_checks_ownership(self):
        a, b = self.patient(1), self.patient(2)
        appt, _ = services.book_appointment(a, self.doctor, self.slot)
        with self.assertRaises(BookingError) as ctx:
            services.cancel_appointment(appt, b)
        self.assertEqual(ctx.exception.code, "NOT_YOUR_APPOINTMENT")
        appt.refresh_from_db()
        self.assertEqual(appt.status, "BOOKED")

    def test_reschedule_is_atomic(self):
        a, b = self.patient(1), self.patient(2)
        old, _ = services.book_appointment(a, self.doctor, self.slot)
        services.book_appointment(b, self.doctor, self.slot2)
        with self.assertRaises(BookingError):
            services.reschedule_appointment(old, self.slot2, a)  # target already taken
        old.refresh_from_db()
        self.assertEqual(old.status, "BOOKED")  # nothing changed
        free = self.slot2 + timedelta(minutes=20)
        new, created = services.reschedule_appointment(old, free, a)
        old.refresh_from_db()
        self.assertTrue(created)
        self.assertEqual((old.status, new.status), ("CANCELLED", "BOOKED"))


class WaitlistRecoveryTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        self.a = services.get_or_create_patient("9800000001", "Asha")
        self.b = services.get_or_create_patient("9800000002", "Bhavna")
        self.c = services.get_or_create_patient("9800000003", "Chetan")
        self.d = services.get_or_create_patient("9800000004", "Divya")
        self.appt, _ = services.book_appointment(self.a, self.doctor, self.slot)
        for p in (self.b, self.c):
            services.join_waitlist(p, self.doctor, self.day, self.day, "morning")

    def cancel(self):
        with self.commits():
            services.cancel_appointment(self.appt, self.a)

    def test_cancel_automatically_offers_slot_to_waitlist(self):
        self.cancel()
        offers = SlotOffer.objects.filter(start_at=self.slot, status="OFFERED")
        self.assertEqual(offers.count(), 2)  # WAITLIST_OFFER_FANOUT=2
        self.assertEqual(AutomationLog.objects.filter(kind="SLOT_OFFER").count(), 2)
        self.assertEqual(AutomationLog.objects.filter(kind="CANCEL_CONFIRMATION", patient=self.a).count(), 1)

    def test_offered_slot_is_held_for_regular_booking(self):
        self.cancel()
        with self.assertRaises(BookingError) as ctx:
            services.book_appointment(self.d, self.doctor, self.slot)
        self.assertEqual(ctx.exception.code, "SLOT_HELD")

    def test_two_accepts_only_first_wins_loser_gets_alternatives(self):
        self.cancel()
        r1 = services.accept_offer(self.b)
        r2 = services.accept_offer(self.c)
        self.assertTrue(r1.success)
        self.assertEqual(r2.code, "SLOT_TAKEN")
        self.assertTrue(r2.alternatives)
        self.assertEqual(Appointment.objects.filter(doctor=self.doctor, start_at=self.slot, status="BOOKED").count(), 1)
        self.assertEqual(Appointment.objects.get(doctor=self.doctor, start_at=self.slot, status="BOOKED").patient, self.b)
        self.b.refresh_from_db(); self.c.refresh_from_db()
        self.assertEqual(self.b.stage, Stage.BOOKED)
        self.assertEqual(WaitlistEntry.objects.get(patient=self.c).status, "WAITING")  # C stays waitlisted

    def test_decline_passes_slot_to_next_patient(self):
        with self.settings(WAITLIST_OFFER_FANOUT=1):
            self.cancel()
            self.assertEqual(SlotOffer.objects.get(status="OFFERED").entry.patient, self.b)
            with self.commits():
                services.decline_offer(self.b)
            self.assertEqual(SlotOffer.objects.get(status="OFFERED").entry.patient, self.c)

    def test_expired_offer_moves_on_and_cannot_be_accepted(self):
        with self.settings(WAITLIST_OFFER_FANOUT=1):
            self.cancel()
            SlotOffer.objects.filter(status="OFFERED").update(expires_at=timezone.now() - timedelta(minutes=1))
            late = services.accept_offer(self.b)
            self.assertEqual(late.code, "OFFER_EXPIRED")
            self.assertFalse(Appointment.objects.filter(patient=self.b, status="BOOKED").exists())
            # scheduler path
            SlotOffer.objects.create(entry=WaitlistEntry.objects.get(patient=self.c), doctor=self.doctor,
                                     start_at=self.slot, expires_at=timezone.now() - timedelta(minutes=1))
            with self.commits():
                self.assertEqual(services.expire_due_offers(), 1)

    def test_no_match_no_offer(self):
        self.cancel()
        SlotOffer.objects.all().delete()
        WaitlistEntry.objects.all().update(status="WAITING", part_of_day="evening")  # slot is a morning one
        self.assertEqual(services.create_offers(self.doctor, self.slot), [])


@skipUnless(connection.vendor == "postgresql", "row-level locking is only meaningful on PostgreSQL")
class ConcurrencyTests(ClinicTransactionTestCase):
    """Real threads against PostgreSQL: exactly one booking may win."""
    def test_parallel_bookings_one_winner(self):
        import threading
        from django.db import connections
        patients = [services.get_or_create_patient(f"97000000{i:02d}", f"T{i}") for i in range(6)]
        results = []

        def go(p):
            try:
                results.append(services.book_appointment(p, self.doctor, self.slot)[1])
            except BookingError as e:
                results.append(e.code)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=go, args=(p,)) for p in patients]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(True), 1, results)
        self.assertEqual(results.count("SLOT_TAKEN"), 5, results)
        self.assertEqual(Appointment.objects.filter(status="BOOKED", start_at=self.slot).count(), 1)

    def test_parallel_offer_accepts_one_winner(self):
        import threading
        from django.db import connections
        owner = services.get_or_create_patient("9600000000", "Owner")
        appt, _ = services.book_appointment(owner, self.doctor, self.slot)
        waiting = [services.get_or_create_patient(f"96000000{i:02d}", f"W{i}") for i in range(1, 5)]
        for w in waiting:
            services.join_waitlist(w, self.doctor, self.day, self.day, "morning")
        with self.settings(WAITLIST_OFFER_FANOUT=4):
            services.cancel_appointment(appt, owner)
            services.create_offers(self.doctor, self.slot)
        results = []

        def go(p):
            try:
                results.append(services.accept_offer(p).code)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=go, args=(p,)) for p in waiting]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count("BOOKED"), 1, results)
        self.assertEqual(results.count("SLOT_TAKEN"), 3, results)
        self.assertEqual(Appointment.objects.filter(status="BOOKED", start_at=self.slot).count(), 1)
