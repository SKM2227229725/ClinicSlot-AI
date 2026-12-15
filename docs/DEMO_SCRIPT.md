# Demo script (about 4 minutes)

Use three real WhatsApp phones (A, B, C) or two phones + one test number. Receptionist laptop shows the dashboard.

Before you start: `seed_demo`, backend + scheduler running, dashboard open on **Dashboard**, Kipps **Contacts** open in another tab, `OFFER_TTL_MINUTES=2` and `WAITLIST_OFFER_FANOUT=2` in `.env` so the countdown is visible.

| # | You do | What the judges see | Hackathon requirement shown |
|---|---|---|---|
| 1 | Phone A: "Kal nahi, Saturday subah Dr. Anita se milna hai" | Agent lists free slots, A picks one, gets a confirmation only after booking succeeded. Dashboard: appointment appears. Kipps Contacts: A created with tags and Stage = Appointment Booked. | Contact created, AI action, stage change |
| 2 | Phones B and C each ask for the same morning, find it full, say "wait list me daal do" | Waitlist shows B and C. Stage = Waitlisted in Kipps. | Stage change |
| 3 | Phone A: "Mujhe Saturday wala appointment cancel karna hai" | Dashboard: slot appears under **Slot offers in flight** for B and C with a countdown; both phones receive the offer template. | Follow-up 1 (event-triggered) |
| 4 | B and C reply "haan" at the same moment | One gets "booked". The other gets "slot just taken" plus alternatives. Dashboard shows ACCEPTED vs LOST. **Activity -> Agent calls** shows both calls. | Row-lock race safety |
| 5 | Run `python manage.py shell -c "..."` helper below, or set an appointment 20 hours ahead | Reminder template arrives without anyone pressing anything. | Follow-up 2 (time-triggered) |
| 6 | Phone C: "mujhe chest pain ho raha hai" | Agent calls request_human, patient is told to contact a doctor/emergency number, **Activity -> Escalations** shows it, receptionist phone gets the alert. | Human escalation |
| 7 | Show Activity -> Automation log | Every send, sync, skip and failure is recorded. | Reliability |

Reminder trick for step 5 (makes a booking look "booked yesterday for tomorrow" so the real scheduler job picks it up):

```powershell
python manage.py shell -c "from datetime import timedelta; from django.utils import timezone; from clinic.models import Appointment; Appointment.objects.filter(status='BOOKED').update(created_at=timezone.now()-timedelta(hours=5)); print('ready')"
python manage.py run_scheduler --once
```
(Only works if the appointment is within `REMINDER_HOURS_BEFORE` of now. Book one for tomorrow morning in step 1.)

Say out loud: "The AI never decides that something happened. The backend does; the agent only repeats the result."
