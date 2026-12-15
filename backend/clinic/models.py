from django.db import models
from django.db.models import Q


class Stage(models.TextChoices):
    NEW_LEAD = "New Lead", "New Lead"
    QUALIFIED = "Qualified", "Qualified"
    BOOKED = "Appointment Booked", "Appointment Booked"
    WAITLISTED = "Waitlisted", "Waitlisted"
    COMPLETED = "Appointment Completed", "Appointment Completed"
    FOLLOW_UP = "Follow-up Required", "Follow-up Required"


class PartOfDay(models.TextChoices):
    ANY = "any", "Any time"
    MORNING = "morning", "Morning (6-12)"
    AFTERNOON = "afternoon", "Afternoon (12-16)"
    EVENING = "evening", "Evening (16-21)"


class Clinic(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    receptionist_phone = models.CharField(max_length=20, blank=True, help_text="Staff WhatsApp number for escalations")
    timezone = models.CharField(max_length=50, default="Asia/Kolkata")

    def __str__(self):
        return self.name


class Doctor(models.Model):
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name="doctors")
    name = models.CharField(max_length=120)
    speciality = models.CharField(max_length=120, blank=True)
    slot_minutes = models.PositiveSmallIntegerField(default=20)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Dr. {self.name}"


class DoctorAvailability(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="availability")
    weekday = models.PositiveSmallIntegerField(help_text="0=Monday ... 6=Sunday")
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["doctor", "weekday", "start_time"], name="uniq_availability_block")]


class Patient(models.Model):
    name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, unique=True, help_text="Normalised +91XXXXXXXXXX")
    language = models.CharField(max_length=20, blank=True)
    stage = models.CharField(max_length=40, choices=Stage.choices, default=Stage.NEW_LEAD)
    kipps_contact_id = models.CharField(max_length=64, blank=True)
    last_crm_sync_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name or 'Patient'} ({self.phone})"


class Appointment(models.Model):
    class Status(models.TextChoices):
        BOOKED = "BOOKED"
        CANCELLED = "CANCELLED"
        COMPLETED = "COMPLETED"
        NO_SHOW = "NO_SHOW"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="appointments")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BOOKED)
    source = models.CharField(max_length=20, default="whatsapp")
    idempotency_key = models.CharField(max_length=100, null=True, blank=True, unique=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at"]
        constraints = [
            # Last line of defence: the database itself refuses a second BOOKED row for the same doctor slot.
            models.UniqueConstraint(
                fields=["doctor", "start_at"], condition=Q(status="BOOKED"), name="uniq_active_slot_per_doctor"
            )
        ]
        indexes = [models.Index(fields=["status", "start_at"])]


class WaitlistEntry(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING"
        OFFERED = "OFFERED"
        BOOKED = "BOOKED"
        CANCELLED = "CANCELLED"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="waitlist_entries")
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="waitlist")
    date_from = models.DateField()
    date_to = models.DateField()
    part_of_day = models.CharField(max_length=10, choices=PartOfDay.choices, default=PartOfDay.ANY)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class SlotOffer(models.Model):
    class Status(models.TextChoices):
        OFFERED = "OFFERED"
        ACCEPTED = "ACCEPTED"
        DECLINED = "DECLINED"
        EXPIRED = "EXPIRED"
        LOST = "LOST"  # someone else got the slot first

    entry = models.ForeignKey(WaitlistEntry, on_delete=models.CASCADE, related_name="offers")
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="offers")
    start_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OFFERED)
    offered_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    responded_at = models.DateTimeField(null=True, blank=True)
    message_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-offered_at"]
        constraints = [models.UniqueConstraint(fields=["entry", "doctor", "start_at"], name="uniq_offer_per_entry_slot")]
        indexes = [models.Index(fields=["status", "expires_at"])]


class Escalation(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN"
        RESOLVED = "RESOLVED"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="escalations")
    appointment = models.ForeignKey(Appointment, null=True, blank=True, on_delete=models.SET_NULL, related_name="escalations")
    reason = models.CharField(max_length=60)
    summary = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Conversation(models.Model):
    """Every call the Kipps agent makes to our API functions, with our answer. Useful for audits and the demo."""
    patient = models.ForeignKey(Patient, null=True, blank=True, on_delete=models.SET_NULL, related_name="conversations")
    endpoint = models.CharField(max_length=60)
    request = models.JSONField(default=dict)
    response = models.JSONField(default=dict)
    success = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AutomationLog(models.Model):
    class Kind(models.TextChoices):
        REMINDER = "REMINDER"
        SLOT_OFFER = "SLOT_OFFER"
        OFFER_EXPIRY = "OFFER_EXPIRY"
        BOOKING_CONFIRMATION = "BOOKING_CONFIRMATION"
        CANCEL_CONFIRMATION = "CANCEL_CONFIRMATION"
        NO_SHOW_REBOOK = "NO_SHOW_REBOOK"
        CRM_SYNC = "CRM_SYNC"
        ESCALATION = "ESCALATION"

    class Result(models.TextChoices):
        SUCCESS = "SUCCESS"
        FAILED = "FAILED"
        SKIPPED = "SKIPPED"

    kind = models.CharField(max_length=24, choices=Kind.choices)
    patient = models.ForeignKey(Patient, null=True, blank=True, on_delete=models.SET_NULL, related_name="automation_logs")
    result = models.CharField(max_length=10, choices=Result.choices)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class WebhookEvent(models.Model):
    """Idempotency store: the same key always returns the same stored response (Kipps may retry)."""
    key = models.CharField(max_length=120, unique=True)
    endpoint = models.CharField(max_length=60)
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
