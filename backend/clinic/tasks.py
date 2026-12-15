"""Celery tasks. Time-based ones run from Celery beat; event-based ones are queued after DB commits."""
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import automation, services
from .kipps_client import KippsError
from .models import Appointment, Clinic, Escalation, SlotOffer, Stage

RETRY = dict(autoretry_for=(KippsError,), retry_backoff=30, retry_kwargs={"max_retries": 3})


@shared_task(**RETRY)
def sync_contact(patient_id):
    from .models import Patient
    automation.sync_patient_to_kipps(Patient.objects.get(pk=patient_id))


@shared_task(**RETRY)
def send_booking_confirmation(appt_id):
    a = Appointment.objects.select_related("patient", "doctor__clinic").get(pk=appt_id)
    automation.send_whatsapp("BOOKING_CONFIRMATION", a.patient, a.patient.phone, "booking_confirmed",
                             [automation.first_name(a.patient), a.doctor.name, automation.appt_label(a)])


@shared_task(**RETRY)
def after_cancel(appt_id):
    """EVENT follow-up: a cancellation immediately offers the freed slot to the waitlist."""
    a = Appointment.objects.select_related("patient", "doctor__clinic").get(pk=appt_id)
    services.create_offers(a.doctor, a.start_at)
    automation.send_whatsapp("CANCEL_CONFIRMATION", a.patient, a.patient.phone, "cancelled",
                             [automation.first_name(a.patient), a.doctor.name, automation.appt_label(a)])


@shared_task(**RETRY)
def send_offer_message(offer_id):
    o = SlotOffer.objects.select_related("entry__patient", "doctor__clinic").get(pk=offer_id)
    if o.status != SlotOffer.Status.OFFERED or o.message_sent_at:
        return
    p = o.entry.patient
    sent = automation.send_whatsapp("SLOT_OFFER", p, p.phone, "slot_offer",
                                    [automation.first_name(p), o.doctor.name, automation.scheduling.label(o.start_at, o.doctor),
                                     str(settings.OFFER_TTL_MINUTES)])
    if sent:
        SlotOffer.objects.filter(pk=o.pk).update(message_sent_at=timezone.now())


@shared_task
def expire_offers():
    return services.expire_due_offers()


@shared_task
def send_due_reminders():
    """TIME follow-up: remind patients whose appointment is within REMINDER_HOURS_BEFORE."""
    now = timezone.now()
    due = Appointment.objects.filter(
        status="BOOKED", reminder_sent_at__isnull=True,
        start_at__gt=now + timedelta(hours=1), start_at__lte=now + timedelta(hours=settings.REMINDER_HOURS_BEFORE),
        created_at__lte=now - timedelta(hours=2),
    ).values_list("id", flat=True)
    sent = 0
    for appt_id in due:
        # claim first (atomic UPDATE) so two workers can never send the same reminder twice
        if not Appointment.objects.filter(pk=appt_id, reminder_sent_at__isnull=True).update(reminder_sent_at=now):
            continue
        a = Appointment.objects.select_related("patient", "doctor__clinic").get(pk=appt_id)
        try:
            ok = automation.send_whatsapp("REMINDER", a.patient, a.patient.phone, "reminder",
                                          [automation.first_name(a.patient), a.doctor.name, automation.appt_label(a)])
        except KippsError:
            ok = False
        if ok:
            sent += 1
        else:
            Appointment.objects.filter(pk=appt_id).update(reminder_sent_at=None)  # retry on the next run
    return sent


@shared_task
def mark_no_shows():
    """TIME follow-up: patients who never showed get a rebooking message and stage Follow-up Required."""
    cutoff = timezone.now() - timedelta(minutes=settings.NO_SHOW_GRACE_MINUTES)
    n = 0
    for a in Appointment.objects.select_related("patient", "doctor__clinic").filter(status="BOOKED", end_at__lt=cutoff):
        if not Appointment.objects.filter(pk=a.pk, status="BOOKED").update(status="NO_SHOW"):
            continue
        with transaction.atomic():
            services.set_stage(a.patient, Stage.FOLLOW_UP)
        try:
            automation.send_whatsapp("NO_SHOW_REBOOK", a.patient, a.patient.phone, "noshow_rebook",
                                     [automation.first_name(a.patient), a.doctor.name, automation.appt_label(a)])
        except KippsError:
            pass
        n += 1
    return n


@shared_task
def escalate_unconfirmed():
    """Reminder sent but no reply for a while -> a human should phone the patient."""
    now = timezone.now()
    n = 0
    for a in Appointment.objects.select_related("patient", "doctor").filter(
            status="BOOKED", confirmed_at__isnull=True, start_at__gt=now,
            reminder_sent_at__lte=now - timedelta(hours=settings.UNCONFIRMED_ESCALATE_AFTER_HOURS)):
        if Escalation.objects.filter(appointment=a, reason="NO_RESPONSE").exists():
            continue
        services.escalate(a.patient, "NO_RESPONSE", f"No reply to the reminder for {automation.appt_label(a)} with Dr. {a.doctor.name}.", a)
        n += 1
    return n


@shared_task(**RETRY)
def notify_receptionist(escalation_id):
    e = Escalation.objects.select_related("patient", "appointment__doctor__clinic").get(pk=escalation_id)
    clinic = (e.appointment.doctor.clinic if e.appointment else Clinic.objects.first())
    phone = clinic.receptionist_phone if clinic else ""
    if not phone:
        automation.log("ESCALATION", e.patient, "SKIPPED", reason="No receptionist_phone on clinic", escalation=e.id)
        return
    automation.send_whatsapp("ESCALATION", e.patient, phone, "staff_alert",
                             [e.reason, e.patient.name or "Patient", e.patient.phone, (e.summary or "-")[:200]])
