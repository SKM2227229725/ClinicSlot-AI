# ClinicSlot AI

WhatsApp-based clinic appointment CRM and automated cancelled-slot recovery system built with Django, PostgreSQL, Celery, React, and Kipps.AI.

## Current Integration Status

| Feature | Status | Notes |
|---|---|---|
| Kipps credentials / API connectivity | Live verified | `GET /test/` returns `200 OK`; `manage.py kipps_check` passes |
| Kipps Contacts, custom fields & tags | Live API setup verified | `manage.py kipps_setup` provisioned 4 custom fields and 8 tags |
| Booking, cancellation & rescheduling | Local backend verified | Verified via unit tests and local HTTP + PostgreSQL runs |
| Waitlist & race-condition handling | Local backend verified | Verified via `select_for_update()` + partial unique constraint |
| Celery worker & Beat scheduling | Local execution verified | `send_due_reminders` executed via Redis + Celery worker |
| Kipps WhatsApp Agent | Blocked / not connected | Organization reports `whatsapp_integration_allowed: false` on `Free` plan |
| WhatsApp message delivery | Not verified | Guarded in `automation.py` (`SKIPPED` when `KIPPS_WHATSAPP_AGENT_UUID` is unset) |
| Agent calls through simulator | Simulated | Tested locally with `scripts/simulate_agent.py` |

## Problem Statement and Solution

Clinics lose consultation slots when patients cancel at the last minute. Staff have to call waitlisted patients manually, leaving slots unused.

ClinicSlot AI keeps the Django + PostgreSQL backend as the single source of truth and automates:
1. Appointment slot lookup, booking, cancellation, and rescheduling via Agent API functions.
2. Immediate waitlist offers when a booked slot is cancelled.
3. Race-safe offer acceptance so only one patient wins a freed slot.
4. Scheduled 24-hour reminders, offer expirations, no-show detection, and staff escalations.
5. Contact synchronization to Kipps.AI Contacts with tags and custom fields.

## Implemented Features

- **Agent API Functions** (`backend/clinic/agent_api.py`): 11 endpoints under `/api/agent/*` protected by `X-Agent-Key` / `Authorization: Bearer` and `Idempotency-Key`.
- **Race-Safe Booking & Waitlist** (`backend/clinic/services.py`, `backend/clinic/models.py`): Uses `transaction.atomic()`, `Doctor.objects.select_for_update()`, `SlotOffer.objects.select_for_update()`, and `UniqueConstraint(fields=["doctor", "start_at"], condition=Q(status="BOOKED"))`.
- **Date/Time Parsing** (`backend/clinic/dates.py`): Resolves common English, Hindi, and Hinglish date/time phrases (such as `aaj`, `kal`, `subah`, `shaam`) into `Asia/Kolkata` slot windows.
- **Background Tasks** (`backend/clinic/tasks.py`, `backend/config/celery.py`): Celery Beat schedules `send-due-reminders`, `expire-slot-offers`, `mark-no-shows`, and `escalate-unconfirmed`.
- **Receptionist Console** (`frontend/src/pages/`): React + TypeScript dashboard for Appointments, Waitlist & Offers, Patients, Doctors, and Activity & Automation logs.

## System Architecture

Solid arrows represent verified local/live paths; dashed arrows represent designed WhatsApp paths currently blocked by Kipps organization permissions.

```mermaid
flowchart LR
    P["Patient (WhatsApp)"] -.->|"Messages (blocked)"| KA["Kipps.AI WhatsApp Agent"]
    KA -.->|"API Functions (not connected)"| API["Django REST API"]
    SIM["scripts/simulate_agent.py"] -->|"HTTP X-Agent-Key"| API
    API <-->|"ACID + Row Locks"| DB[("PostgreSQL")]
    API -->|"on_commit tasks"| CEL["Celery Worker & Beat"]
    CEL <-->|"Broker"| RED[("Redis")]
    CEL -->|"Contacts / Tags / Fields"| CRM["Kipps Contacts CRM"]
    CEL -.->|"WhatsApp Templates (SKIPPED)"| KA
    REC["Receptionist"] -->|"Token Auth"| UI["React + TypeScript Dashboard"]
    UI <-->|"REST API"| API
```

## How Kipps.AI Is Used

**Live verified:**
- Kipps Contacts API (`GET/POST /api/v1/contacts/contacts/`, `PATCH /api/v1/contacts/contacts/{id}/`) in `backend/clinic/kipps_client.py`.
- Custom fields (`POST /api/v1/contacts/custom-fields/`) and tags (`POST /api/v1/contacts/tags/`) provisioned via `manage.py kipps_setup`.
- `Stage` is stored as a Kipps custom field (`KIPPS_FIELD_STAGE="Stage"`) because the Kipps OpenAPI v1 spec does not expose a separate stage endpoint.

**Designed, blocked, or not connected:**
- Live Kipps WhatsApp Agent (`KIPPS_WHATSAPP_AGENT_UUID` is unset).
- Kipps API Functions being called by a live WhatsApp Agent.
- WhatsApp template delivery (`POST /integrations/external/whatsapp/send-template/`).
- The Kipps organization (`Personal-1119`) currently reports `whatsapp_integration_allowed: false` and `whatsapp_addon: null`. When `KIPPS_WHATSAPP_AGENT_UUID` is empty, `automation.send_whatsapp()` logs `SKIPPED` (`WhatsApp channel not connected`) instead of calling Kipps.

See [docs/KIPPS_SETUP.md](docs/KIPPS_SETUP.md) for Kipps dashboard setup details.

## SAVE → ACTION → FOLLOW-UP Workflow

| Step | What the Application Does | Source File | Verification Status |
|---|---|---|---|
| **SAVE** | Creates/updates patient in PostgreSQL and syncs contact, tags, and `Stage` custom field to Kipps Contacts | `backend/clinic/services.py`, `backend/clinic/automation.py` | Local + live Kipps API setup verified |
| **ACTION** | Checks availability, books/cancels/reschedules appointments, joins waitlist, and resolves competing offers | `backend/clinic/agent_api.py`, `backend/clinic/services.py` | Local backend & simulator verified |
| **FOLLOW-UP** | Queues `after_cancel`, `send_due_reminders`, `expire_offers`, `mark_no_shows`, and `escalate_unconfirmed` | `backend/clinic/tasks.py`, `backend/config/celery.py` | Local Celery execution verified; live WhatsApp delivery not verified |

## Agent API and Appointment Workflow

```mermaid
sequenceDiagram
    participant P1 as Patient A
    participant API as Django REST API
    participant CEL as Celery Worker
    participant P2 as Patient B (Waitlist)
    participant P3 as Patient C (Waitlist)

    P1->>API: POST /api/agent/cancel_appointment
    API->>API: Set status = CANCELLED (atomic)
    API-->>P1: 200 OK (CANCELLED)
    API->>CEL: on_commit -> after_cancel
    CEL->>API: create_offers(doctor, start_at)
    P2->>API: POST /api/agent/accept_slot_offer
    P3->>API: POST /api/agent/accept_slot_offer
    Note over API: Doctor row locked via select_for_update()
    API-->>P2: 200 OK (BOOKED)
    API-->>P3: 200 OK (SLOT_TAKEN + alternatives)
```

Endpoints in `backend/clinic/urls.py`:
- **Agent (`/api/agent/*`, `X-Agent-Key`)**: `get_available_slots`, `book_appointment`, `cancel_appointment`, `reschedule_appointment`, `join_waitlist`, `offer_slot_to_waitlist`, `accept_slot_offer`, `decline_slot_offer`, `confirm_appointment`, `request_human`, `my_appointments`.
- **Dashboard (`/api/*`, DRF `TokenAuthentication`)**: `health/`, `auth/login/`, `stats/`, `appointments/`, `patients/`, `doctors/`, `waitlist/`, `offers/`, `escalations/`, `automation-logs/`, `conversations/`.

## Installation and Setup

### Backend (Windows PowerShell)
```powershell
.\scripts\setup.ps1
```
Edit `backend\.env` with your PostgreSQL and Kipps credentials, then run:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo --receptionist 91XXXXXXXXXX
python manage.py runserver 127.0.0.1:8000
```
In separate terminals (with Redis running):
```powershell
cd backend
.\.venv\Scripts\celery.exe -A config worker -l info --pool=solo
```
```powershell
cd backend
.\.venv\Scripts\celery.exe -A config beat -l info
```

### Frontend
```powershell
cd frontend
npm install
npm run dev -- --port 5173
```

## Environment Variables

Configured in `backend/.env` (see `backend/.env.example` for placeholders):
- Django: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `TIME_ZONE`
- Database & Redis: `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `REDIS_URL`
- Agent Auth: `AGENT_API_KEY`
- Kipps.AI: `KIPPS_BASE_URL`, `KIPPS_API_KEY`, `KIPPS_AUTH_PREFIX`, `KIPPS_WHATSAPP_AGENT_UUID`, `KIPPS_WORKFLOW_CAMPAIGN_UUID`

## Testing and Verification Evidence

| Check | Command | Actual Result |
|---|---|---|
| Django check | `python manage.py check` | `System check identified no issues (0 silenced).` |
| Migrations | `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| Unit & API tests | `python manage.py test clinic` | `Ran 40 tests in 6.646s` — `OK` (mocked Kipps HTTP) |
| Frontend TypeScript | `npx tsc --noEmit` | Exit code `0` |
| Frontend build | `npm run build` | `vite build` succeeded (49 modules) |
| Celery worker | `celery -A config worker -l info --pool=solo` | `send_due_reminders` succeeded in `0.147s` via Redis |
| Kipps auth & setup | `python manage.py kipps_check` / `kipps_setup` | `GET /test/` `200 OK`; 4 custom fields & 8 tags created |
| Docker config | `docker compose -f docker-compose.prod.yml config -q` | Exit code `0` (config syntax validated; full container deploy not run) |

End-to-end simulator (no WhatsApp required):
```powershell
python scripts/simulate_agent.py --key <AGENT_API_KEY>
```

## Screenshots and Workflow Diagrams

See [docs/SCREENSHOT_GUIDE.md](docs/SCREENSHOT_GUIDE.md) for the list of screenshots to capture before submission.

## Demo Video

[Add demo video URL here]

Suggested 5-minute outline (see [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)):
1. Problem & architecture overview (0:00–0:45)
2. Seeded clinic & dashboard walkthrough (0:45–1:30)
3. Booking, waitlist, cancellation & concurrent recovery via `simulate_agent.py` (1:30–3:30)
4. Kipps Contacts CRM sync & custom fields/tags (3:30–4:15)
5. Celery reminders/expiration & honest WhatsApp status (4:15–5:00)

## Limitations and Future Improvements

- **Kipps WhatsApp Activation**: Requires `whatsapp_integration_allowed: true` on the Kipps organization and `KIPPS_WHATSAPP_AGENT_UUID` in `backend/.env`.
- **Conversational NLU**: `dates.py` handles Hindi/Hinglish/English date and time phrases; full free-form conversational NLU relies on the Kipps.AI Agent once connected.
- **Docker**: `docker-compose.prod.yml` config is validated, but full multi-container runtime deployment has not been executed.

## Repository Structure

```text
ClinicSlotAI/
├── backend/
│   ├── clinic/                 # models, services, agent_api, dashboard_api, tasks, kipps_client, tests
│   ├── config/                 # settings, urls, celery
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── docs/
│   ├── DEMO_SCRIPT.md
│   ├── KIPPS_SETUP.md
│   └── SCREENSHOT_GUIDE.md
├── frontend/
│   └── src/                    # React + TypeScript dashboard
├── scripts/
│   ├── setup.ps1
│   └── simulate_agent.py
├── docker-compose.prod.yml
└── README.md
```
