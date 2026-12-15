import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("clinicslot")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Time-based automations. Each task is idempotent, so overlapping runs are safe.
app.conf.beat_schedule = {
    "send-due-reminders": {"task": "clinic.tasks.send_due_reminders", "schedule": crontab(minute="*/5")},
    "expire-slot-offers": {"task": "clinic.tasks.expire_offers", "schedule": crontab(minute="*")},
    "mark-no-shows": {"task": "clinic.tasks.mark_no_shows", "schedule": crontab(minute="*/10")},
    "escalate-unconfirmed": {"task": "clinic.tasks.escalate_unconfirmed", "schedule": crontab(minute="*/15")},
}
