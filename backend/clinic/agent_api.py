"""HTTP functions the Kipps WhatsApp Agent calls (configure them as API Functions in the Kipps dashboard).

Rules:
  * Auth: header `X-Agent-Key: <AGENT_API_KEY>` (or `Authorization: Bearer <AGENT_API_KEY>`).
  * Business outcomes always return HTTP 200 with {"success": bool, "code": str, "message": str, "data": {}}.
    The agent must only tell the patient something happened when success == true.
  * Malformed input -> 400. Bad key -> 403.
  * Send `Idempotency-Key` (or `idempotency_key` in the body): the same key returns the same stored answer.
"""
import hmac
from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from . import dates, scheduling, services
from .models import Appointment, Conversation, Patient, SlotOffer, Stage, WebhookEvent
from .services import BookingError

PHONE_KEYS = ("phone", "phone_number", "mobile", "whatsapp_number", "contact_number")


class HasAgentKey(BasePermission):
    def has_permission(self, request, view):
        key = settings.AGENT_API_KEY
        if not key:
            return False
        sent = request.headers.get("X-Agent-Key") or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return bool(sent) and hmac.compare_digest(sent.encode(), key.encode())


class Reply(Exception):
    """Raise inside a handler to return a business outcome."""
    def __init__(self, success, code, message, data=None):
        self.payload = {"success": success, "code": code, "message": message, "data": data or {}}


def ok(message, data=None, code="OK"):
    return Reply(True, code, message, data)


def fail(code, message, data=None):
    return Reply(False, code, message, data)


def slot_dict(dt, doctor):
    return {"start": dt.isoformat(), "label": scheduling.label(dt, doctor)}


def appt_dict(a):
    return {"appointment_id": a.id, "doctor": a.doctor.name, "start": a.start_at.isoformat(),
            "label": scheduling.label(a.start_at, a.doctor), "status": a.status}


class AgentFunction(APIView):
    authentication_classes = []
    permission_classes = [HasAgentKey]
    name = ""

    def get_phone(self, data, required=True):
        for k in PHONE_KEYS:
            if data.get(k):
                return services.normalize_phone(data[k])
        if required:
            raise fail("PHONE_REQUIRED", "The patient's phone number is required.")
        return None

    def handle(self, request, data):
        raise NotImplementedError

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        key = request.headers.get("Idempotency-Key") or data.get("idempotency_key")
        store_key = f"{self.name}:{key}" if key else None
        if store_key:
            seen = WebhookEvent.objects.filter(key=store_key).first()
            if seen:
                return Response(seen.response)
        try:
            self.handle(request, data)
            raise fail("NO_RESULT", "Nothing was done.")
        except Reply as r:
            payload = r.payload
        except BookingError as e:
            payload = {"success": False, "code": e.code, "message": e.message,
                       "data": {"alternatives": [slot_dict(s, e.doctor) if e.doctor else {"start": s.isoformat()} for s in e.alternatives]}}
        patient = Patient.objects.filter(phone=self.get_phone(data, False) or "").first() if data else None
        safe_req = {k: v for k, v in data.items() if k != "api_key"}
        Conversation.objects.create(patient=patient, endpoint=self.name, request=safe_req, response=payload, success=payload["success"])
        if store_key:
            try:
                WebhookEvent.objects.create(key=store_key, endpoint=self.name, response=payload)
            except IntegrityError:
                pass
        return Response(payload)

    # ---- shared helpers -------------------------------------------------
    def pick_doctor(self, query):
        matches = services.resolve_doctor(query)
        if not matches:
            raise fail("DOCTOR_NOT_FOUND", "No matching doctor found.",
                       {"doctors": [{"name": d.name, "speciality": d.speciality} for d in services.resolve_doctor()]})
        if len(matches) > 1:
            raise fail("NEED_DOCTOR", "Which doctor would the patient like to see?",
                       {"doctors": [{"name": d.name, "speciality": d.speciality} for d in matches]})
        return matches[0]

    def pick_slot(self, doctor, slot_start, date_phrase, time_phrase):
        tz = scheduling.clinic_tz(doctor)
        if slot_start:
            dt = parse_datetime(str(slot_start))
            if not dt:
                raise fail("BAD_SLOT", "slot_start must be an ISO 8601 datetime.")
            return dt if timezone.is_aware(dt) else dt.replace(tzinfo=tz)
        res = dates.resolve(date_phrase, scheduling.local_today(doctor), time_phrase)
        if not res.has_date:
            raise fail("NEED_DATE", "Ask the patient which day they want.")
        grid = scheduling.available_slots(doctor, res.date, res.date, res.part_of_day, res.window_start, res.window_end)
        if res.exact_time:
            exact = datetime.combine(res.date, res.exact_time, tzinfo=tz)
            if exact in grid:
                return exact
            raise fail("TIME_NOT_AVAILABLE", "That exact time is not free.",
                       {"slots": [slot_dict(s, doctor) for s in scheduling.available_slots(doctor, res.date, res.date, limit=6)]})
        if not grid:
            raise fail("NO_SLOTS", "No free slots in that window.",
                       {"suggestions": [slot_dict(s, doctor) for s in scheduling.available_slots(doctor, res.date, res.date + timedelta(days=7), limit=4)],
                        "can_join_waitlist": True})
        raise fail("NEED_SLOT_CHOICE", "Several slots are free. Ask the patient to choose one.",
                   {"slots": [slot_dict(s, doctor) for s in grid[:6]]})

    def upcoming(self, patient):
        return list(Appointment.objects.filter(patient=patient, status="BOOKED", start_at__gt=timezone.now())
                    .select_related("doctor__clinic").order_by("start_at"))

    def pick_appointment(self, patient, data):
        appts = self.upcoming(patient)
        if data.get("appointment_id"):
            appts = [a for a in appts if str(a.id) == str(data["appointment_id"])]
            if not appts:
                raise fail("NOT_FOUND", "No upcoming appointment with that id for this patient.")
        elif data.get("date_phrase"):
            res = dates.resolve(data["date_phrase"], scheduling.local_today(appts[0].doctor) if appts else timezone.localdate())
            if res.has_date:
                appts = [a for a in appts if a.start_at.astimezone(scheduling.clinic_tz(a.doctor)).date() == res.date]
        if not appts:
            raise fail("NO_APPOINTMENT", "This patient has no matching upcoming appointment.")
        if len(appts) > 1:
            raise fail("NEED_CLARIFICATION", "Which appointment?", {"appointments": [appt_dict(a) for a in appts]})
        return appts[0]


class GetAvailableSlots(AgentFunction):
    name = "get_available_slots"

    def handle(self, request, data):
        doctors = services.resolve_doctor(data.get("doctor"))
        if not doctors:
            raise fail("DOCTOR_NOT_FOUND", "No matching doctor found.")
        phone = self.get_phone(data, required=False)
        if phone:
            p = services.get_or_create_patient(phone, data.get("name", ""))
            if p.stage == Stage.NEW_LEAD:
                services.set_stage(p, Stage.QUALIFIED)
        out = []
        for d in doctors[:3]:
            today = scheduling.local_today(d)
            res = dates.resolve(data.get("date_phrase"), today, data.get("time_phrase"))
            d_from = res.date or today
            d_to = res.date or today + timedelta(days=int(data.get("days") or 7))
            slots = scheduling.available_slots(d, d_from, d_to, res.part_of_day, res.window_start, res.window_end, limit=6)
            out.append({"doctor": d.name, "speciality": d.speciality, "slots": [slot_dict(s, d) for s in slots]})
        if not any(x["slots"] for x in out):
            raise fail("NO_SLOTS", "No free slots for that request. Offer the waitlist.", {"doctors": out, "can_join_waitlist": True})
        raise ok("Free slots found.", {"doctors": out})


class BookAppointment(AgentFunction):
    name = "book_appointment"

    def handle(self, request, data):
        phone = self.get_phone(data)
        doctor = self.pick_doctor(data.get("doctor"))
        patient = services.get_or_create_patient(phone, data.get("name", ""), data.get("language", ""))
        start = self.pick_slot(doctor, data.get("slot_start"), data.get("date_phrase"), data.get("time_phrase"))
        appt, created = services.book_appointment(patient, doctor, start, idempotency_key=data.get("idempotency_key") or request.headers.get("Idempotency-Key"))
        raise ok("Appointment booked." if created else "Appointment already booked.", appt_dict(appt), "BOOKED" if created else "ALREADY_BOOKED")


class CancelAppointment(AgentFunction):
    name = "cancel_appointment"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        if not patient:
            raise fail("NO_PATIENT", "No patient found for this number.")
        appt = self.pick_appointment(patient, data)
        services.cancel_appointment(appt, patient)
        raise ok("Appointment cancelled. The slot is being offered to waiting patients.", appt_dict(appt), "CANCELLED")


class RescheduleAppointment(AgentFunction):
    name = "reschedule_appointment"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        if not patient:
            raise fail("NO_PATIENT", "No patient found for this number.")
        old = self.pick_appointment(patient, {"appointment_id": data.get("appointment_id")})
        new_start = self.pick_slot(old.doctor, data.get("new_slot_start"), data.get("new_date_phrase"), data.get("new_time_phrase"))
        new, created = services.reschedule_appointment(old, new_start, patient, data.get("idempotency_key") or request.headers.get("Idempotency-Key"))
        raise ok("Appointment rescheduled.", appt_dict(new), "RESCHEDULED")


class JoinWaitlist(AgentFunction):
    name = "join_waitlist"

    def handle(self, request, data):
        doctor = self.pick_doctor(data.get("doctor"))
        patient = services.get_or_create_patient(self.get_phone(data), data.get("name", ""), data.get("language", ""))
        today = scheduling.local_today(doctor)
        res = dates.resolve(data.get("date_phrase"), today, data.get("time_phrase"))
        d_from = res.date or today
        d_to = res.date or d_from + timedelta(days=int(data.get("days") or 7))
        part = data.get("part_of_day") or res.part_of_day
        entry, created = services.join_waitlist(patient, doctor, d_from, d_to, part if part in ("any", "morning", "afternoon", "evening") else "any")
        raise ok("Added to the waitlist. We will message if a matching slot opens." if created else "Already on the waitlist.",
                 {"waitlist_id": entry.id, "doctor": doctor.name, "from": str(d_from), "to": str(d_to), "part_of_day": entry.part_of_day}, "WAITLISTED")


class OfferSlotToWaitlist(AgentFunction):
    """Staff / test trigger. The normal path is automatic (cancel -> offer)."""
    name = "offer_slot_to_waitlist"

    def handle(self, request, data):
        doctor = self.pick_doctor(data.get("doctor"))
        start = self.pick_slot(doctor, data.get("slot_start"), None, None) if data.get("slot_start") else None
        if not start:
            raise fail("BAD_SLOT", "slot_start is required.")
        offers = services.create_offers(doctor, start)
        raise ok(f"{len(offers)} offer(s) created.", {"offers": [o.id for o in offers]}, "OFFERED")


class AcceptSlotOffer(AgentFunction):
    name = "accept_slot_offer"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        if not patient:
            raise fail("NO_PATIENT", "No patient found for this number.")
        res = services.accept_offer(patient, data.get("offer_id"))
        if res.success:
            raise ok("Slot booked from the waitlist.", appt_dict(res.appointment), "BOOKED")
        raise fail(res.code, res.message, {"alternatives": [slot_dict(s, res.doctor) if res.doctor else {"start": s.isoformat()} for s in res.alternatives]})


class DeclineSlotOffer(AgentFunction):
    name = "decline_slot_offer"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        offer = services.decline_offer(patient, data.get("offer_id")) if patient else None
        if not offer:
            raise fail("NO_ACTIVE_OFFER", "There is no open offer.")
        raise ok("Offer declined. The patient stays on the waitlist.", code="DECLINED")


class ConfirmAppointment(AgentFunction):
    name = "confirm_appointment"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        if not patient:
            raise fail("NO_PATIENT", "No patient found for this number.")
        appt = self.pick_appointment(patient, data)
        Appointment.objects.filter(pk=appt.pk).update(confirmed_at=timezone.now())
        raise ok("Attendance confirmed.", appt_dict(appt), "CONFIRMED")


class RequestHuman(AgentFunction):
    name = "request_human"

    def handle(self, request, data):
        patient = services.get_or_create_patient(self.get_phone(data), data.get("name", ""))
        reason = str(data.get("reason") or "HUMAN_REQUESTED")[:60].upper().replace(" ", "_")
        esc = services.escalate(patient, reason, str(data.get("summary") or ""))
        raise ok("The receptionist has been notified and will contact the patient.", {"escalation_id": esc.id}, "ESCALATED")


class MyAppointments(AgentFunction):
    name = "my_appointments"

    def handle(self, request, data):
        patient = Patient.objects.filter(phone=self.get_phone(data)).first()
        appts = self.upcoming(patient) if patient else []
        raise ok("Upcoming appointments." if appts else "No upcoming appointments.", {"appointments": [appt_dict(a) for a in appts]})
