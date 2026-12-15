# ClinicSlot AI

WhatsApp appointment agent for small clinics, built on the **Kipps.AI WhatsApp Agent**, **Kipps Contacts** and a Django backend.
Headline feature: **a cancelled slot is recovered automatically** by offering it to waitlisted patients on WhatsApp, with race-safe booking.

```
Patient (WhatsApp) <-> Kipps WhatsApp Agent --API Functions--> Django REST + PostgreSQL  (source of truth)
                                                                  |-- Kipps Contacts API: upsert by phone, tags, custom fields, Stage
Celery beat or run_scheduler --> reminders, offer expiry, no-show rebooking, unconfirmed escalation
                                 --> Kipps send-template (WhatsApp templates)
React dashboard  <------------------ token-auth REST API
```

## Hackathon requirements -> where they live

| Requirement | Implementation |
|---|---|
| Contact created/updated in Kipps with tags/custom fields | `automation.sync_patient_to_kipps` -> `kipps_client.upsert_contact` (search by phone first, so no duplicates) |
| At least 1 AI action | Agent calls `book_appointment`, `cancel_appointment`, `join_waitlist`, `accept_slot_offer` ... (`agent_api.py`) |
| At least 2 automated follow-ups | Time: 24h reminder (`tasks.send_due_reminders`), no-show rebooking. Event: cancellation -> waitlist offer (`tasks.after_cancel`), offer expiry -> next patient |
| Stage change on the contact | `services.set_stage` on every transition, mirrored to the Kipps custom field `Stage` (see "Known gaps") |
| Voice fallback (bonus) | Not built. Hook point: `kipps_client.trigger_workflow` |

## Safety rules the code enforces

- The agent never decides that something happened: every function returns `success`, and the agent prompt forbids confirming otherwise.
- Dates are resolved by `dates.py` (deterministic Hinglish rules), never by the LLM.
- One doctor row is locked with `SELECT ... FOR UPDATE` while booking/accepting; a partial unique index (`uniq_active_slot_per_doctor`) is the final guard.
- A live waitlist offer **holds** the slot; unrelated bookings get `SLOT_HELD` until it is accepted or expires.
- Repeated agent calls are safe: `Idempotency-Key` store + natural idempotency (same patient, same slot returns the existing booking).
- Reminder sending claims the row with an atomic `UPDATE ... WHERE reminder_sent_at IS NULL`, so two workers never double-send.
- If Kipps is not configured or a call fails, the action is logged as `SKIPPED`/`FAILED` in the Automation log. Nothing is faked.
- No medical advice: the agent prompt restricts it to administration and escalates symptoms.

## Run it (Windows PowerShell)

Prerequisites: Python 3.11+, Node 20+, PostgreSQL 15+ (or `docker compose up -d db` from this folder).

```powershell
# 1) Backend  -- folder: ClinicSlotAI\backend
cd ClinicSlotAI\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # then edit .env (DB password, AGENT_API_KEY, Kipps values)
python manage.py migrate
python manage.py createsuperuser        # this login is also the dashboard login
python manage.py seed_demo --receptionist 91XXXXXXXXXX
python manage.py runserver
# expected: "Starting development server at http://127.0.0.1:8000/"

# 2) Follow-up scheduler -- NEW terminal, same folder, venv active
# Simple (no Redis): set CELERY_TASK_ALWAYS_EAGER=true in .env, then
python manage.py run_scheduler
# Production-style (needs Redis, set CELERY_TASK_ALWAYS_EAGER=false):
#   celery -A config worker -l info --pool=solo
#   celery -A config beat -l info

# 3) Dashboard -- NEW terminal, folder: ClinicSlotAI\frontend
cd ClinicSlotAI\frontend
copy .env.example .env
npm install
npm run dev
# open http://localhost:5173 and sign in with the superuser

# 4) Public URL for Kipps -- NEW terminal
cloudflared tunnel --url http://127.0.0.1:8000
```

Then follow `docs/KIPPS_SETUP.md` (templates, API Functions, agent prompt) and rehearse `docs/DEMO_SCRIPT.md`.

Check Kipps connectivity any time:
```powershell
python manage.py kipps_check
python manage.py kipps_setup
```

## Tests

```powershell
python manage.py test clinic
```
39 tests. On PostgreSQL this includes real multi-threaded tests: 6 simultaneous bookings of one slot -> exactly 1 wins; 4 simultaneous offer acceptances -> exactly 1 wins.
Point the tests at PostgreSQL by keeping `DB_NAME` set in `.env` (they create a throw-away `test_...` database). On SQLite the two thread tests are skipped.

## Agent API (what Kipps calls)

`POST /api/agent/<function>` with header `X-Agent-Key` (or `Authorization: Bearer`). Always HTTP 200 for business outcomes:
`{"success": bool, "code": "BOOKED|SLOT_TAKEN|NEED_SLOT_CHOICE|...", "message": "...", "data": {...}}`.
Functions and field lists: `docs/KIPPS_SETUP.md`. Docstring with all rules: top of `backend/clinic/agent_api.py`.

## Known gaps (be honest about these in the submission)

1. **Stage**: the Kipps API spec has no stage/pipeline endpoint. Stage is written as a custom field (`Stage`, single-select). Confirm in your account that this is what judges will see, or ask the Kipps team for the native field.
2. **Not documented by Kipps, verify in your account**: base URL, exact `Authorization` format, WhatsApp-agent API Functions UI, how the patient's phone reaches a function, template `parameters` format, template approval time.
3. Receptionist escalation is a WhatsApp template message to `Clinic.receptionist_phone` plus the dashboard queue; it does not use Kipps Inbox handoff.
4. Voice fallback, multi-clinic roles and analytics beyond the dashboard counters are not built.
5. The Kipps client has been tested with mocked HTTP only (isolated tests). Nothing here has been run against your live Kipps account yet.

## Layout

```
backend/config/            settings, celery, urls
backend/clinic/models.py   Clinic, Doctor, DoctorAvailability, Patient, Appointment, WaitlistEntry,
                           SlotOffer, Escalation, Conversation, AutomationLog, WebhookEvent
backend/clinic/services.py booking, cancel, reschedule, waitlist, offers, escalation (all rules)
backend/clinic/dates.py    Hinglish date/time resolver
backend/clinic/scheduling.py  slot grid and availability
backend/clinic/agent_api.py   functions called by the Kipps agent
backend/clinic/kipps_client.py / automation.py / tasks.py   Kipps integration + follow-ups
backend/clinic/dashboard_api.py   receptionist API
frontend/src/              React + TypeScript + Tailwind dashboard
docs/                      Kipps setup + demo script
```
