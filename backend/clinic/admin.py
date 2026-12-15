from django.contrib import admin

from . import models

for m in (models.Clinic, models.Doctor, models.DoctorAvailability, models.Patient, models.Appointment,
          models.WaitlistEntry, models.SlotOffer, models.Escalation, models.Conversation, models.AutomationLog, models.WebhookEvent):
    admin.site.register(m)
