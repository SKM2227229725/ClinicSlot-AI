from datetime import datetime, time, timedelta

from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from clinic import scheduling
from clinic.models import Clinic, Doctor, DoctorAvailability
from config.celery import app as celery_app

celery_app.conf.task_always_eager = True  # run follow-up tasks inline in tests
celery_app.conf.task_eager_propagates = False


class ClinicFixture:
    def setUp(self):
        self.clinic = Clinic.objects.create(name="Test Clinic", receptionist_phone="+919000000000")
        self.doctor = Doctor.objects.create(clinic=self.clinic, name="Anita Sharma", speciality="General Physician", slot_minutes=20)
        for wd in range(7):
            DoctorAvailability.objects.create(doctor=self.doctor, weekday=wd, start_time=time(10), end_time=time(13))
            DoctorAvailability.objects.create(doctor=self.doctor, weekday=wd, start_time=time(17), end_time=time(20))
        self.day = scheduling.local_today(self.doctor) + timedelta(days=3)
        tz = scheduling.clinic_tz(self.doctor)
        self.slot = datetime.combine(self.day, time(10, 0), tzinfo=tz)
        self.slot2 = datetime.combine(self.day, time(10, 20), tzinfo=tz)

    def commits(self):
        return self.captureOnCommitCallbacks(execute=True)


_SETTINGS = dict(AGENT_API_KEY="test-key", WAITLIST_OFFER_FANOUT=2, OFFER_TTL_MINUTES=15, KIPPS_BASE_URL="", KIPPS_API_KEY="")


@override_settings(**_SETTINGS)
class ClinicTestCase(ClinicFixture, TestCase):
    """Fast tests: each test runs inside one rolled-back transaction."""


@override_settings(**_SETTINGS)
class ClinicTransactionTestCase(ClinicFixture, TransactionTestCase):
    """For real multi-threaded tests: data is genuinely committed so other connections can see it."""
