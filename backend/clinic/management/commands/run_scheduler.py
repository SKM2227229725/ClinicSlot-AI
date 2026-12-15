import logging
import time

from django.core.management.base import BaseCommand

from clinic import tasks

log = logging.getLogger(__name__)

JOBS = [  # (name, function, every N seconds)
    ("expire_offers", tasks.expire_offers, 30),
    ("send_due_reminders", tasks.send_due_reminders, 120),
    ("mark_no_shows", tasks.mark_no_shows, 300),
    ("escalate_unconfirmed", tasks.escalate_unconfirmed, 300),
]


class Command(BaseCommand):
    help = ("Runs the time-based follow-ups in one process, without Redis/Celery beat. Same task code, same logs. "
            "Use with CELERY_TASK_ALWAYS_EAGER=true. For production-style runs use celery worker + beat instead.")

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run every job once and exit")

    def handle(self, *args, **opts):
        last = {name: 0.0 for name, _, _ in JOBS}
        self.stdout.write(self.style.SUCCESS("Scheduler started (Ctrl+C to stop)."))
        while True:
            now = time.monotonic()
            for name, fn, every in JOBS:
                if opts["once"] or now - last[name] >= every:
                    last[name] = now
                    try:
                        result = fn()  # call the task function directly; no broker needed
                        self.stdout.write(f"{name}: {result}")
                    except Exception:  # one failing job must never stop the others
                        log.exception("job %s failed", name)
            if opts["once"]:
                return
            time.sleep(5)
