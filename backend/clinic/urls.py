from django.http import JsonResponse
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import agent_api as agent
from . import dashboard_api as dash

router = DefaultRouter()
router.register("appointments", dash.AppointmentViewSet, basename="appointment")
router.register("patients", dash.PatientViewSet, basename="patient")
router.register("doctors", dash.DoctorViewSet, basename="doctor")
router.register("waitlist", dash.WaitlistViewSet, basename="waitlist")
router.register("offers", dash.OfferViewSet, basename="offer")
router.register("escalations", dash.EscalationViewSet, basename="escalation")
router.register("automation-logs", dash.LogViewSet, basename="automationlog")
router.register("conversations", dash.ConversationViewSet, basename="conversation")


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/", health),
    path("setup/seed-demo-doctor/", dash.seed_demo_doctor),
    path("auth/login/", obtain_auth_token),
    path("stats/", dash.stats),
    path("agent/get_available_slots", agent.GetAvailableSlots.as_view()),
    path("agent/book_appointment", agent.BookAppointment.as_view()),
    path("agent/cancel_appointment", agent.CancelAppointment.as_view()),
    path("agent/reschedule_appointment", agent.RescheduleAppointment.as_view()),
    path("agent/join_waitlist", agent.JoinWaitlist.as_view()),
    path("agent/offer_slot_to_waitlist", agent.OfferSlotToWaitlist.as_view()),
    path("agent/accept_slot_offer", agent.AcceptSlotOffer.as_view()),
    path("agent/decline_slot_offer", agent.DeclineSlotOffer.as_view()),
    path("agent/confirm_appointment", agent.ConfirmAppointment.as_view()),
    path("agent/request_human", agent.RequestHuman.as_view()),
    path("agent/my_appointments", agent.MyAppointments.as_view()),
    path("", include(router.urls)),
]
