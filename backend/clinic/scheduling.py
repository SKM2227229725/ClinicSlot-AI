"""Slot grid + availability. Slots are computed from DoctorAvailability, never stored."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from .models import Appointment, Doctor, PartOfDay, SlotOffer

WINDOWS = {
    PartOfDay.MORNING: (time(6), time(12)),
    PartOfDay.AFTERNOON: (time(12), time(16)),
    PartOfDay.EVENING: (time(16), time(21)),
}


def clinic_tz(doctor: Doctor) -> ZoneInfo:
    return ZoneInfo(doctor.clinic.timezone or settings.TIME_ZONE)


def local_today(doctor: Doctor):
    return timezone.now().astimezone(clinic_tz(doctor)).date()


def grid_for_day(doctor: Doctor, day):
    """Every bookable start time of a doctor on one date (timezone-aware), ignoring bookings."""
    tz = clinic_tz(doctor)
    step = timedelta(minutes=doctor.slot_minutes)
    out = []
    for block in doctor.availability.filter(weekday=day.weekday()):
        cur = datetime.combine(day, block.start_time, tzinfo=tz)
        end = datetime.combine(day, block.end_time, tzinfo=tz)
        while cur + step <= end:
            out.append(cur)
            cur += step
    return sorted(out)


def in_window(dt_local, part_of_day, w_start=None, w_end=None):
    if w_start and w_end:
        return w_start <= dt_local.time() < w_end
    if part_of_day in WINDOWS:
        a, b = WINDOWS[part_of_day]
        return a <= dt_local.time() < b
    return True


def busy_starts(doctor: Doctor, start, end, ignore_offer_ids=()):
    """Slot starts that are booked, or temporarily held by a live waitlist offer."""
    booked = set(Appointment.objects.filter(
        doctor=doctor, status=Appointment.Status.BOOKED, start_at__gte=start, start_at__lt=end
    ).values_list("start_at", flat=True))
    held = set(SlotOffer.objects.filter(
        doctor=doctor, status=SlotOffer.Status.OFFERED, expires_at__gt=timezone.now(),
        start_at__gte=start, start_at__lt=end,
    ).exclude(id__in=ignore_offer_ids).values_list("start_at", flat=True))
    return booked | held


def available_slots(doctor, date_from, date_to, part_of_day="any", w_start=None, w_end=None, limit=None):
    tz = clinic_tz(doctor)
    lead = timezone.now() + timedelta(minutes=settings.MIN_BOOKING_LEAD_MINUTES)
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to, time.max, tzinfo=tz)
    busy = busy_starts(doctor, start, end)
    out, day = [], date_from
    while day <= date_to:
        for s in grid_for_day(doctor, day):
            if s <= lead or s in busy:
                continue
            if in_window(s.astimezone(tz), part_of_day, w_start, w_end):
                out.append(s)
                if limit and len(out) >= limit:
                    return out
        day += timedelta(days=1)
    return out


def label(dt, doctor) -> str:
    local = dt.astimezone(clinic_tz(doctor))
    return local.strftime("%a %d %b, %I:%M %p").replace(" 0", " ")
