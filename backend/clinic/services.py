"""Business rules. The backend (not the AI agent) decides whether anything actually happened."""
import re
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import scheduling
from .models import (
    Appointment, Doctor, Escalation, Patient, SlotOffer, Stage, WaitlistEntry,
)


class BookingError(Exception):
    def __init__(self, code, message, alternatives=None):
        super().__init__(message)
        self.code, self.message, self.alternatives = code, message, alternatives or []
        self.doctor = None


# ---------------------------------------------------------------- patients
def normalize_phone(raw) -> str:
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = "91" + digits
    if not 11 <= len(digits) <= 15:
        raise BookingError("INVALID_PHONE", "A valid phone number is required.")
    return "+" + digits


def get_or_create_patient(phone, name="", language=""):
    phone = normalize_phone(phone)
    patient, created = Patient.objects.get_or_create(phone=phone, defaults={"name": name or "", "language": language or ""})
    changed = []
    if name and not patient.name:
        patient.name, _ = name, changed.append("name")
    if language and patient.language != language:
        patient.language = language
        changed.append("language")
    if changed:
        patient.save(update_fields=changed)
    if created:
        set_stage(patient, Stage.NEW_LEAD)
    return patient


def set_stage(patient, stage):
    """Local source of truth for the journey stage; mirrored to Kipps Contacts after commit."""
    if patient.stage != stage:
        patient.stage = stage
        patient.save(update_fields=["stage"])
    from . import tasks
    transaction.on_commit(lambda: tasks.sync_contact.delay(patient.id))


def resolve_doctor(query=None):
    qs = Doctor.objects.filter(is_active=True).select_related("clinic")
    if query:
        q = str(query).strip().lower().replace("dr.", "").replace("dr ", "").strip()
        matches = [d for d in qs if q in d.name.lower() or q in d.speciality.lower()]
    else:
        matches = list(qs)
    return matches


# ---------------------------------------------------------------- booking
def _lock_doctor(doctor):
    return Doctor.objects.select_for_update().get(pk=doctor.pk)


def book_appointment(patient, doctor, start_at, *, idempotency_key=None, source="whatsapp", via_offer=None):
    """Create an appointment atomically. Raises BookingError if it cannot be done."""
    if idempotency_key:
        existing = Appointment.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing, False
    try:
        with transaction.atomic():
            doctor = _lock_doctor(doctor)  # serialises concurrent bookings for this doctor
            if start_at not in scheduling.grid_for_day(doctor, start_at.astimezone(scheduling.clinic_tz(doctor)).date()):
                raise BookingError("NOT_A_SLOT", "That time is not an available slot for this doctor.")
            if start_at <= timezone.now() + timedelta(minutes=settings.MIN_BOOKING_LEAD_MINUTES):
                raise BookingError("PAST_SLOT", "That time is too soon or already passed.")
            mine = Appointment.objects.filter(patient=patient, doctor=doctor, start_at=start_at, status="BOOKED").first()
            if mine:
                return mine, False
            if Appointment.objects.filter(doctor=doctor, start_at=start_at, status="BOOKED").exists():
                raise BookingError("SLOT_TAKEN", "That slot has just been taken.")
            # A live waitlist offer reserves the slot for waitlisted patients. The accepter of an offer
            # (verified under the doctor lock by accept_offer) is allowed through; everyone else is held out.
            if via_offer is None and SlotOffer.objects.filter(
                    doctor=doctor, start_at=start_at, status="OFFERED", expires_at__gt=timezone.now()).exists():
                raise BookingError("SLOT_HELD", "That slot is currently reserved for another patient.")
            if Appointment.objects.filter(patient=patient, start_at=start_at, status="BOOKED").exists():
                raise BookingError("PATIENT_BUSY", "You already have another appointment at that time.")
            try:
                with transaction.atomic():
                    appt = Appointment.objects.create(
                        patient=patient, doctor=doctor, start_at=start_at,
                        end_at=start_at + timedelta(minutes=doctor.slot_minutes),
                        source=source, idempotency_key=idempotency_key,
                    )
            except IntegrityError:
                if idempotency_key:
                    dup = Appointment.objects.filter(idempotency_key=idempotency_key).first()
                    if dup:
                        return dup, False
                raise BookingError("SLOT_TAKEN", "That slot has just been taken.")
            set_stage(patient, Stage.BOOKED)
            from . import tasks
            transaction.on_commit(lambda: tasks.send_booking_confirmation.delay(appt.id))
            return appt, True
    except BookingError as e:
        e.doctor = doctor
        if e.code in ("SLOT_TAKEN", "SLOT_HELD") and not e.alternatives:
            wanted = max(start_at.astimezone(scheduling.clinic_tz(doctor)).date(), scheduling.local_today(doctor))
            e.alternatives = scheduling.available_slots(doctor, wanted, wanted + timedelta(days=7), limit=4)
        raise


@transaction.atomic
def cancel_appointment(appointment, patient=None):
    """Cancel and free the slot. If `patient` is given, ownership is verified."""
    appt = Appointment.objects.select_for_update().select_related("doctor", "patient").get(pk=appointment.pk)
    if patient is not None and appt.patient_id != patient.id:
        raise BookingError("NOT_YOUR_APPOINTMENT", "This appointment belongs to a different patient.")
    if appt.status != Appointment.Status.BOOKED:
        raise BookingError("NOT_ACTIVE", "This appointment is not active.")
    appt.status = Appointment.Status.CANCELLED
    appt.save(update_fields=["status", "updated_at"])
    if not WaitlistEntry.objects.filter(patient=appt.patient, status__in=["WAITING", "OFFERED"]).exists() \
            and not Appointment.objects.filter(patient=appt.patient, status="BOOKED").exists():
        set_stage(appt.patient, Stage.QUALIFIED)
    from . import tasks
    transaction.on_commit(lambda: tasks.after_cancel.delay(appt.id))  # event-triggered follow-up
    return appt


def reschedule_appointment(appointment, new_start, patient, idempotency_key=None):
    """Book the new slot and cancel the old one in ONE transaction; nothing changes if the new slot fails."""
    with transaction.atomic():
        old = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if old.patient_id != patient.id:
            raise BookingError("NOT_YOUR_APPOINTMENT", "This appointment belongs to a different patient.")
        if old.status != Appointment.Status.BOOKED:
            raise BookingError("NOT_ACTIVE", "This appointment is not active.")
        new, created = book_appointment(patient, old.doctor, new_start, idempotency_key=idempotency_key)
        if created:
            cancel_appointment(old, patient)
            set_stage(patient, Stage.BOOKED)
        return new, created


# ---------------------------------------------------------------- waitlist
def entry_matches(entry, start_at):
    local = start_at.astimezone(scheduling.clinic_tz(entry.doctor))
    return entry.date_from <= local.date() <= entry.date_to and scheduling.in_window(local, entry.part_of_day)


def join_waitlist(patient, doctor, date_from, date_to, part_of_day="any"):
    existing = WaitlistEntry.objects.filter(
        patient=patient, doctor=doctor, status__in=["WAITING", "OFFERED"], date_from=date_from, date_to=date_to,
        part_of_day=part_of_day).first()
    if existing:
        return existing, False
    entry = WaitlistEntry.objects.create(patient=patient, doctor=doctor, date_from=date_from, date_to=date_to, part_of_day=part_of_day)
    set_stage(patient, Stage.WAITLISTED)
    return entry, True


def create_offers(doctor, start_at):
    """Offer a freed slot to the next eligible waiting patients (up to WAITLIST_OFFER_FANOUT at once)."""
    with transaction.atomic():
        doctor = _lock_doctor(doctor)
        now = timezone.now()
        if start_at <= now + timedelta(minutes=settings.MIN_BOOKING_LEAD_MINUTES):
            return []
        if Appointment.objects.filter(doctor=doctor, start_at=start_at, status="BOOKED").exists():
            return []
        live = SlotOffer.objects.filter(doctor=doctor, start_at=start_at, status="OFFERED", expires_at__gt=now).count()
        need = settings.WAITLIST_OFFER_FANOUT - live
        if need <= 0:
            return []
        already = set(SlotOffer.objects.filter(doctor=doctor, start_at=start_at).values_list("entry__patient_id", flat=True))
        created = []
        for entry in WaitlistEntry.objects.select_related("patient", "doctor__clinic").filter(
                doctor=doctor, status="WAITING").order_by("created_at"):
            if len(created) >= need:
                break
            if entry.patient_id in already or not entry_matches(entry, start_at):
                continue
            if Appointment.objects.filter(patient=entry.patient, start_at=start_at, status="BOOKED").exists():
                continue
            offer = SlotOffer.objects.create(
                entry=entry, doctor=doctor, start_at=start_at,
                expires_at=now + timedelta(minutes=settings.OFFER_TTL_MINUTES))
            entry.status = WaitlistEntry.Status.OFFERED
            entry.save(update_fields=["status"])
            created.append(offer)
        from . import tasks
        for o in created:
            transaction.on_commit(lambda oid=o.id: tasks.send_offer_message.delay(oid))
        return created


class OfferResult:
    def __init__(self, code, appointment=None, alternatives=None, message="", doctor=None):
        self.code, self.appointment, self.alternatives, self.message, self.doctor = code, appointment, alternatives or [], message, doctor

    @property
    def success(self):
        return self.code == "BOOKED"


def _active_offer(patient, offer_id=None):
    qs = SlotOffer.objects.filter(entry__patient=patient, status="OFFERED").select_related("doctor", "entry")
    if offer_id:
        qs = qs.filter(pk=offer_id)
    return qs.order_by("-offered_at").first()


def accept_offer(patient, offer_id=None):
    """First successful transaction wins. Losers get LOST plus alternative slots. Never raises for normal outcomes."""
    probe = _active_offer(patient, offer_id)
    if not probe:
        # The patient may be answering an offer that closed a moment ago (someone else won, or it timed out).
        recent = (SlotOffer.objects.filter(entry__patient=patient, status__in=["LOST", "EXPIRED"],
                                           responded_at__gte=timezone.now() - timedelta(hours=1))
                  .select_related("doctor", "entry").order_by("-responded_at").first())
        if recent:
            code = "SLOT_TAKEN" if recent.status == SlotOffer.Status.LOST else "OFFER_EXPIRED"
            msg = "That slot was filled by someone else." if code == "SLOT_TAKEN" else "This offer has expired."
            return OfferResult(code, alternatives=_alternatives(recent.entry, recent.doctor), message=msg, doctor=recent.doctor)
        return OfferResult("NO_ACTIVE_OFFER", message="There is no open slot offer for this patient.")
    with transaction.atomic():
        doctor = _lock_doctor(probe.doctor)  # everyone accepting for this doctor queues here
        offer = SlotOffer.objects.select_for_update().select_related("entry").get(pk=probe.pk)
        now = timezone.now()
        if offer.status != SlotOffer.Status.OFFERED:
            return _lost(offer, doctor, "That slot was filled by someone else.")
        if offer.expires_at <= now:
            offer.status, offer.responded_at = SlotOffer.Status.EXPIRED, now
            offer.save(update_fields=["status", "responded_at"])
            _release_entry(offer.entry)
            return OfferResult("OFFER_EXPIRED", alternatives=_alternatives(offer.entry, doctor), message="This offer has expired.", doctor=doctor)
        try:
            appt, _ = book_appointment(patient, doctor, offer.start_at, source="waitlist_offer", via_offer=offer)
        except BookingError as e:
            if e.code in ("SLOT_TAKEN", "SLOT_HELD"):
                return _lost(offer, doctor, e.message)
            return OfferResult(e.code, message=e.message)
        offer.status, offer.responded_at = SlotOffer.Status.ACCEPTED, now
        offer.save(update_fields=["status", "responded_at"])
        offer.entry.status = WaitlistEntry.Status.BOOKED
        offer.entry.save(update_fields=["status"])
        # every other patient who was offered this slot has lost
        for other in SlotOffer.objects.select_for_update().filter(doctor=doctor, start_at=offer.start_at, status="OFFERED").exclude(pk=offer.pk):
            other.status, other.responded_at = SlotOffer.Status.LOST, now
            other.save(update_fields=["status", "responded_at"])
            _release_entry(other.entry)
        return OfferResult("BOOKED", appointment=appt)


def _lost(offer, doctor, message):
    offer.status, offer.responded_at = SlotOffer.Status.LOST, timezone.now()
    offer.save(update_fields=["status", "responded_at"])
    _release_entry(offer.entry)
    return OfferResult("SLOT_TAKEN", alternatives=_alternatives(offer.entry, doctor), message=message, doctor=doctor)


def _release_entry(entry):
    if entry.status == WaitlistEntry.Status.OFFERED:
        entry.status = WaitlistEntry.Status.WAITING
        entry.save(update_fields=["status"])


def _alternatives(entry, doctor, limit=3):
    return scheduling.available_slots(doctor, max(entry.date_from, scheduling.local_today(doctor)), entry.date_to,
                                      part_of_day=entry.part_of_day, limit=limit)


def decline_offer(patient, offer_id=None):
    with transaction.atomic():
        probe = _active_offer(patient, offer_id)
        if not probe:
            return None
        doctor = _lock_doctor(probe.doctor)
        offer = SlotOffer.objects.select_for_update().select_related("entry").get(pk=probe.pk)
        if offer.status != SlotOffer.Status.OFFERED:
            return offer
        offer.status, offer.responded_at = SlotOffer.Status.DECLINED, timezone.now()
        offer.save(update_fields=["status", "responded_at"])
        _release_entry(offer.entry)
    create_offers(doctor, offer.start_at)  # try the next patient straight away
    return offer


def expire_due_offers():
    """Called by the scheduler. Returns the number of offers expired."""
    now = timezone.now()
    due = list(SlotOffer.objects.filter(status="OFFERED", expires_at__lte=now).select_related("doctor", "entry"))
    slots = set()
    for o in due:
        with transaction.atomic():
            o = SlotOffer.objects.select_for_update().select_related("entry", "doctor").get(pk=o.pk)
            if o.status != SlotOffer.Status.OFFERED:
                continue
            o.status, o.responded_at = SlotOffer.Status.EXPIRED, now
            o.save(update_fields=["status", "responded_at"])
            _release_entry(o.entry)
            slots.add((o.doctor_id, o.start_at))
    for doctor_id, start_at in slots:
        if not create_offers(Doctor.objects.select_related("clinic").get(pk=doctor_id), start_at):
            from .automation import log
            log("OFFER_EXPIRY", None, "SUCCESS", slot=start_at.isoformat(), next_offer=False)
    return len(due)


# ---------------------------------------------------------------- escalation
def escalate(patient, reason, summary="", appointment=None):
    esc = Escalation.objects.create(patient=patient, reason=reason, summary=summary[:2000], appointment=appointment)
    from . import tasks
    transaction.on_commit(lambda: tasks.notify_receptionist.delay(esc.id))
    return esc
