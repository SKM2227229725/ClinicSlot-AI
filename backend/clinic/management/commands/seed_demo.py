from datetime import time

from django.core.management.base import BaseCommand

from clinic.models import Clinic, Doctor, DoctorAvailability


class Command(BaseCommand):
    help = "Create a demo clinic with two doctors (Mon-Sat, morning + evening blocks). Safe to run twice."

    def add_arguments(self, parser):
        parser.add_argument("--receptionist", default="", help="Receptionist WhatsApp number for escalations")

    def handle(self, *args, **opts):
        clinic, _ = Clinic.objects.get_or_create(name="Sehat Care Clinic", defaults={"phone": "", "timezone": "Asia/Kolkata"})
        if opts["receptionist"]:
            clinic.receptionist_phone = opts["receptionist"]
            clinic.save(update_fields=["receptionist_phone"])
        for name, spec in (("Anita Sharma", "General Physician"), ("Rohit Verma", "Dentist")):
            doc, _ = Doctor.objects.get_or_create(clinic=clinic, name=name, defaults={"speciality": spec, "slot_minutes": 20})
            for wd in range(0, 6):
                for start, end in ((time(10, 0), time(13, 0)), (time(17, 0), time(20, 0))):
                    DoctorAvailability.objects.get_or_create(doctor=doc, weekday=wd, start_time=start, defaults={"end_time": end})
        self.stdout.write(self.style.SUCCESS("Demo clinic ready: 2 doctors, Mon-Sat 10:00-13:00 and 17:00-20:00."))
