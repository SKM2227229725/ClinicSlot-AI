from django.conf import settings
from django.core.management.base import BaseCommand

from clinic import kipps_client
from clinic.models import Stage


class Command(BaseCommand):
    help = "Create the custom fields and tags ClinicSlot AI writes to Kipps Contacts (idempotent: duplicates are reported, not fatal)."

    def handle(self, *args, **opts):
        fields = [
            (settings.KIPPS_FIELD_STAGE, "single_select", [s.value for s in Stage]),
            (settings.KIPPS_FIELD_NEXT_APPT, "text", None),
            (settings.KIPPS_FIELD_DOCTOR, "text", None),
            (settings.KIPPS_FIELD_APPT_STATUS, "text", None),
        ]
        tags = ["clinicslot", "on-waitlist"] + [f"stage-{s.value.lower().replace(' ', '-')}" for s in Stage]
        for name, type_, options in fields:
            self._try(f"custom field '{name}'", lambda n=name, t=type_, o=options: kipps_client.create_custom_field(n, t, o))
        for t in tags:
            self._try(f"tag '{t}'", lambda t=t: kipps_client.create_tag(t))

    def _try(self, label, fn):
        try:
            fn()
            self.stdout.write(self.style.SUCCESS(f"created {label}"))
        except kipps_client.KippsError as e:
            self.stdout.write(self.style.WARNING(f"{label}: {e}"))
