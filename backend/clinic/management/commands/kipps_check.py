from django.core.management.base import BaseCommand

from clinic import kipps_client


class Command(BaseCommand):
    help = "Verify KIPPS_BASE_URL and the Authorization format with one harmless read-only call."

    def handle(self, *args, **opts):
        if not kipps_client.configured():
            self.stderr.write("KIPPS_BASE_URL / KIPPS_API_KEY not set in backend/.env")
            return
        try:
            data = kipps_client.ping()
        except kipps_client.KippsError as e:
            self.stderr.write(f"FAILED: {e}\nIf this is 401/403 try KIPPS_AUTH_PREFIX='Bearer '. If 404, recheck KIPPS_BASE_URL.")
            return
        count = data.get("count") if isinstance(data, dict) else len(data)
        self.stdout.write(self.style.SUCCESS(f"Kipps API reachable. Contacts visible: {count}"))
