"""Outbound automations: WhatsApp templates + Kipps Contacts sync. Everything is written to AutomationLog."""
import logging

from django.conf import settings
from django.utils import timezone

from . import kipps_client, scheduling
from .models import AutomationLog, Appointment, Patient

logger = logging.getLogger(__name__)


def log(kind, patient, result, **detail):
    return AutomationLog.objects.create(kind=kind, patient=patient, result=result, detail=detail)


def send_whatsapp(kind, patient, to_phone, template_key, params):
    """Send an approved template through Kipps. Never pretends: SKIPPED if Kipps or WhatsApp is not configured."""
    name = settings.TEMPLATES_WA[template_key]
    if not kipps_client.configured():
        log(kind, patient, "SKIPPED", reason="Kipps not configured", template=name, params=params)
        return False
    if not settings.KIPPS_WHATSAPP_AGENT_UUID:
        log(kind, patient, "SKIPPED", reason="WhatsApp channel not connected", template=name, params=params)
        return False
    try:
        kipps_client.send_template(to_phone, name, params)
    except kipps_client.KippsError as e:
        log(kind, patient, "FAILED", template=name, params=params, error=str(e))
        raise
    log(kind, patient, "SUCCESS", template=name, params=params, to=to_phone)
    return True


def appt_label(appt):
    return scheduling.label(appt.start_at, appt.doctor)


def _slug(text):
    return text.lower().replace(" ", "-")


def contact_payload(patient):
    appts = patient.appointments.select_related("doctor").order_by("start_at")
    nxt = appts.filter(status="BOOKED", start_at__gte=timezone.now()).first()
    last = appts.last()
    first, _, rest = (patient.name or "Patient").partition(" ")
    tags = ["clinicslot", f"stage-{_slug(patient.stage)}"]
    if patient.waitlist_entries.filter(status__in=["WAITING", "OFFERED"]).exists():
        tags.append("on-waitlist")
    fields = {
        settings.KIPPS_FIELD_STAGE: patient.stage,
        settings.KIPPS_FIELD_NEXT_APPT: nxt.start_at.isoformat() if nxt else "",
        settings.KIPPS_FIELD_DOCTOR: (nxt or last).doctor.name if (nxt or last) else "",
        settings.KIPPS_FIELD_APPT_STATUS: last.status if last else "",
    }
    return first, rest, tags, fields


def sync_patient_to_kipps(patient: Patient):
    if not kipps_client.configured():
        log("CRM_SYNC", patient, "SKIPPED", reason="Kipps not configured")
        return False
    first, rest, tags, fields = contact_payload(patient)
    try:
        contact = kipps_client.upsert_contact(patient.phone, first, rest, tags, fields, contact_id=patient.kipps_contact_id or None)
    except kipps_client.KippsError as e:
        log("CRM_SYNC", patient, "FAILED", error=str(e), stage=patient.stage)
        raise
    patient.kipps_contact_id = str(contact.get("id") or patient.kipps_contact_id or "")
    patient.last_crm_sync_at = timezone.now()
    patient.save(update_fields=["kipps_contact_id", "last_crm_sync_at"])
    log("CRM_SYNC", patient, "SUCCESS", stage=patient.stage, tags=tags, custom_fields=fields, contact_id=patient.kipps_contact_id)
    return True


def first_name(patient):
    return (patient.name or "there").split(" ")[0]
