"""Receptionist dashboard API (token auth, staff users only)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from . import scheduling, services
from .models import (
    Appointment, AutomationLog, Conversation, Doctor, Escalation, Patient, SlotOffer, Stage, WaitlistEntry,
)
from .services import BookingError


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    patient_phone = serializers.CharField(source="patient.phone", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)

    class Meta:
        model = Appointment
        fields = ["id", "patient_name", "patient_phone", "doctor_name", "start_at", "end_at", "status", "source",
                  "confirmed_at", "reminder_sent_at", "created_at"]


class PatientSerializer(serializers.ModelSerializer):
    appointments_count = serializers.IntegerField(source="appointments.count", read_only=True)

    class Meta:
        model = Patient
        fields = ["id", "name", "phone", "language", "stage", "kipps_contact_id", "last_crm_sync_at", "appointments_count", "created_at"]


class DoctorSerializer(serializers.ModelSerializer):
    clinic_name = serializers.CharField(source="clinic.name", read_only=True)
    hours = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = ["id", "name", "speciality", "clinic_name", "slot_minutes", "is_active", "hours"]

    def get_hours(self, d):
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return [f"{days[a.weekday]} {a.start_time:%H:%M}-{a.end_time:%H:%M}" for a in d.availability.order_by("weekday", "start_time")]


class WaitlistSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    patient_phone = serializers.CharField(source="patient.phone", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)

    class Meta:
        model = WaitlistEntry
        fields = ["id", "patient_name", "patient_phone", "doctor_name", "date_from", "date_to", "part_of_day", "status", "created_at"]


class OfferSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="entry.patient.name", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)

    class Meta:
        model = SlotOffer
        fields = ["id", "patient_name", "doctor_name", "start_at", "status", "offered_at", "expires_at", "responded_at"]


class EscalationSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    patient_phone = serializers.CharField(source="patient.phone", read_only=True)

    class Meta:
        model = Escalation
        fields = ["id", "patient_name", "patient_phone", "reason", "summary", "status", "created_at", "resolved_at"]


class LogSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True, default="")

    class Meta:
        model = AutomationLog
        fields = ["id", "kind", "result", "patient_name", "detail", "created_at"]


class ConversationSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True, default="")

    class Meta:
        model = Conversation
        fields = ["id", "endpoint", "patient_name", "request", "response", "success", "created_at"]


class AppointmentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        qs = Appointment.objects.select_related("patient", "doctor").order_by("-start_at")
        status = self.request.query_params.get("status")
        return qs.filter(status=status.upper()) if status else qs

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        a = self.get_object()
        if a.status != "BOOKED":
            return Response({"detail": "Only booked appointments can be completed."}, status=400)
        a.status = "COMPLETED"
        a.save(update_fields=["status", "updated_at"])
        services.set_stage(a.patient, Stage.COMPLETED)
        return Response(AppointmentSerializer(a).data)

    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        a = self.get_object()
        if a.status != "BOOKED":
            return Response({"detail": "Only booked appointments can be marked no-show."}, status=400)
        a.status = "NO_SHOW"
        a.save(update_fields=["status", "updated_at"])
        services.set_stage(a.patient, Stage.FOLLOW_UP)
        return Response(AppointmentSerializer(a).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        try:
            a = services.cancel_appointment(self.get_object())
        except BookingError as e:
            return Response({"detail": e.message}, status=400)
        return Response(AppointmentSerializer(a).data)


class PatientViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PatientSerializer
    queryset = Patient.objects.order_by("-created_at")


class DoctorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DoctorSerializer
    queryset = Doctor.objects.select_related("clinic").order_by("name")


class WaitlistViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WaitlistSerializer
    queryset = WaitlistEntry.objects.select_related("patient", "doctor").order_by("-created_at")


class OfferViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OfferSerializer
    queryset = SlotOffer.objects.select_related("entry__patient", "doctor").order_by("-offered_at")


class EscalationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EscalationSerializer
    queryset = Escalation.objects.select_related("patient").order_by("-created_at")

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        e = self.get_object()
        e.status, e.resolved_at = "RESOLVED", timezone.now()
        e.save(update_fields=["status", "resolved_at"])
        return Response(EscalationSerializer(e).data)


class LogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LogSerializer
    queryset = AutomationLog.objects.select_related("patient").order_by("-created_at")


class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ConversationSerializer
    queryset = Conversation.objects.select_related("patient").order_by("-created_at")


@api_view(["GET"])
def stats(request):
    now = timezone.now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = now - timedelta(days=7)
    cancelled = Appointment.objects.filter(status="CANCELLED", updated_at__gte=week).count()
    recovered = SlotOffer.objects.filter(status="ACCEPTED", responded_at__gte=week).count()
    return Response({
        "upcoming": Appointment.objects.filter(status="BOOKED", start_at__gte=now).count(),
        "today": Appointment.objects.filter(status="BOOKED", start_at__gte=day_start, start_at__lt=day_start + timedelta(days=1)).count(),
        "cancelled_7d": cancelled,
        "slots_recovered_7d": recovered,
        "recovery_rate_7d": round(100 * recovered / cancelled) if cancelled else 0,
        "waiting": WaitlistEntry.objects.filter(status__in=["WAITING", "OFFERED"]).count(),
        "live_offers": SlotOffer.objects.filter(status="OFFERED", expires_at__gt=now).count(),
        "open_escalations": Escalation.objects.filter(status="OPEN").count(),
        "no_shows_7d": Appointment.objects.filter(status="NO_SHOW", updated_at__gte=week).count(),
        "stages": {s.value: Patient.objects.filter(stage=s.value).count() for s in Stage},
    })
