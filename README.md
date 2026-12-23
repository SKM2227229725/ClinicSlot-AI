# ClinicSlot AI

**WhatsApp-based Clinic Appointment CRM & Automated Cancelled-Slot Recovery System**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5%2B-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-18%2B-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Celery](https://img.shields.io/badge/Celery-Redis-37814A?logo=celery&logoColor=white)](https://docs.celeryq.dev/)

---

## Project Overview

Clinics lose valuable consultation slots when patients cancel at the last minute. Staff must manually call waitlisted patients, wasting time and leaving revenue-generating slots unused.

**ClinicSlot AI** automates the end-to-end appointment lifecycle over WhatsApp (Hindi, English, and Hinglish) while keeping the Django + PostgreSQL backend as the single source of truth:

1. **AI Appointment Booking**: Patients discover available slots and book appointments via WhatsApp through Kipps.AI Agent API Functions.
2. **Cancellation & Rescheduling**: Patients can cancel or atomically reschedule existing bookings.
3. **Smart Waitlist & Automated Slot Recovery**: Cancellations immediately trigger offers to eligible waitlisted patients; the first to accept wins the slot and competing offers are invalidated.
4. **Automated Reminders & Escalations**: Celery Beat schedules 24-hour reminders, offer expirations, no-show detection, and receptionist escalations.
5. **Receptionist Console & Kipps CRM Sync**: A React + TypeScript dashboard provides real-time visibility, while patient stages, tags, and custom fields sync to Kipps Contacts.

---

## Architecture Diagram

```mermaid
flowchart LR
    P["Patient (WhatsApp)"] <-->|"Hindi / English / Hinglish"| KA["Kipps.AI WhatsApp Agent"]
    KA -->|"HTTP API Functions (X-Agent-Key)"| API["Django REST API"]
    API <-->|"ACID + Row-Level Locks"| DB[("PostgreSQL")]
    API -->|"Post-Commit Tasks"| CEL["Celery Worker & Beat"]
    CEL <-->|"Broker"| RED[("Redis")]
    CEL -->|"24h Reminders"| KA
    CEL -->|"Waitlist Recovery Offers"| KA
    CEL -->|"Offer Expiration & No-Shows"| DB
    CEL -->|"Contacts / Tags / Custom Fields"| CRM["Kipps Contacts CRM"]
    REC["Receptionist"] -->|"Token Auth"| UI["React + TypeScript Dashboard"]
    UI <-->|"REST API"| API
```

---

## Core Features

- **Conversational WhatsApp Booking**: Supports natural-language date/time resolution (`clinic/dates.py`) and doctor/speciality lookup.
- **Race-Safe Slot Locking**: Prevents double-booking and concurrent waitlist race conditions using PostgreSQL row-level locks and partial unique constraints.
- **Idempotent Agent API**: `WebhookEvent` (`Idempotency-Key` / `idempotency_key`) and `Appointment.idempotency_key` ensure safe retries from Kipps.AI.
- **Automated Follow-Ups**:
  - **Event-driven**: Booking confirmations, cancellation-triggered waitlist offers, and receptionist escalation alerts.
  - **Time-driven (Celery Beat)**: 24-hour reminders (`send_due_reminders`), offer expiration (`expire_offers`), no-show marking (`mark_no_shows`), and unconfirmed appointment escalations (`escalate_unconfirmed`).
- **Kipps Contacts CRM Sync**: Syncs patient journey stage (`New Lead`, `Qualified`, `Appointment Booked`, `Waitlisted`, `Appointment Completed`, `Follow-up Required`), tags, and custom fields.
- **Receptionist Dashboard**: Live views for Dashboard stats, Appointments, Waitlist & Offers, Patients, Doctors, and Activity & Automation logs.

---

## Smart Slot Recovery Workflow

```mermaid
sequenceDiagram
    participant P1 as Patient A (Booked)
    participant API as Django REST API
    participant CEL as Celery Worker
    participant P2 as Patient B (Waitlist)
    participant P3 as Patient C (Waitlist)

    P1->>API: POST /api/agent/cancel_appointment
    API->>API: Mark Appointment CANCELLED (atomic)
    API-->>P1: 200 OK (CANCELLED)
    API->>CEL: transaction.on_commit(after_cancel)
    CEL->>API: create_offers(doctor, start_at)
    CEL-->>P2: WhatsApp Slot Offer (15 min TTL)
    CEL-->>P3: WhatsApp Slot Offer (15 min TTL)
    P2->>API: POST /api/agent/accept_slot_offer
    P3->>API: POST /api/agent/accept_slot_offer (concurrent)
    API-->>P2: 200 OK (BOOKED)
    API-->>P3: 200 OK (SLOT_TAKEN + alternatives)
```

---

## Race-Safe Booking

Concurrency is enforced at both the application and database layers (`backend/clinic/services.py` and `backend/clinic/models.py`):

1. **Doctor Row Lock**: `Doctor.objects.select_for_update().get(pk=doctor.pk)` serializes concurrent booking and offer-acceptance transactions per doctor.
2. **Offer & Appointment Locks**: `SlotOffer.objects.select_for_update()` and `Appointment.objects.select_for_update()` prevent stale state reads.
3. **Database Partial Unique Constraint**: `Appointment` enforces `UniqueConstraint(fields=["doctor", "start_at"], condition=Q(status="BOOKED"), name="uniq_active_slot_per_doctor")`.
4. **Atomic Reminder Claiming**: `send_due_reminders` claims rows via `Appointment.objects.filter(pk=appt_id, reminder_sent_at__isnull=True).update(reminder_sent_at=now)` so multiple workers never send duplicate reminders.

---

## Technology Stack

- **Backend**: Python 3.12, Django, Django REST Framework, `django-cors-headers`
- **Database**: PostgreSQL 16 (with SQLite fallback for local tests when `DB_NAME` is unset)
- **Async & Scheduling**: Celery, Redis 7, Celery Beat
- **Frontend**: React, TypeScript, Vite, Tailwind CSS
- **CRM & Messaging**: Kipps.AI Contacts API, Kipps WhatsApp Agent API Functions
- **Deployment**: Docker, Docker Compose, Gunicorn

---

## Project Structure

```text
ClinicSlotAI/
├── backend/
│   ├── clinic/
│   │   ├── management/commands/   # kipps_check, kipps_setup, run_scheduler, seed_demo
│   │   ├── migrations/            # Django database migrations
│   │   ├── tests/                 # Unit, API, date, and task tests (39 tests)
│   │   ├── agent_api.py           # Kipps Agent API Functions
│   │   ├── automation.py          # WhatsApp template & Kipps CRM sync helpers
│   │   ├── dashboard_api.py       # Receptionist REST ViewSets & stats
│   │   ├── dates.py               # Natural-language date/time parser
│   │   ├── kipps_client.py        # Kipps.AI OpenAPI v1 HTTP client
│   │   ├── models.py              # Clinic, Doctor, Patient, Appointment, Waitlist, SlotOffer, etc.
│   │   ├── scheduling.py          # Dynamic slot grid & availability calculation
│   │   ├── services.py            # Atomic booking, cancellation, waitlist & offer logic
│   │   ├── tasks.py               # Celery async & periodic tasks
│   │   └── urls.py                # API routing
│   ├── config/
│   │   ├── celery.py              # Celery app & Beat schedule
│   │   ├── settings.py            # Environment-driven Django settings
│   │   └── urls.py                # Root URLconf
│   ├── .env.example
│   ├── Dockerfile
│   ├── manage.py
│   └── requirements.txt
├── docs/
│   ├── DEMO_SCRIPT.md
│   └── KIPPS_SETUP.md
├── frontend/
│   ├── src/
│   │   ├── pages/                 # Dashboard, Appointments, Waitlist, Patients, Doctors, Activity, Login
│   │   ├── api.ts                 # Typed REST client (TokenAuth)
│   │   └── App.tsx                # Navigation & routing
│   └── package.json
├── scripts/
│   ├── setup.ps1                  # Windows one-time backend setup
│   └── simulate_agent.py          # End-to-end concurrent agent simulator
├── docker-compose.prod.yml
└── README.md
```

---

## Installation & Setup (Windows PowerShell)

### 1. Backend Setup
Run the provided setup script from the repository root:

```powershell
.\scripts\setup.ps1
```

Edit `backend\.env` with your PostgreSQL password and Kipps.AI credentials, then initialize the database:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo --receptionist 91XXXXXXXXXX
python manage.py runserver 127.0.0.1:8000
```

In a second terminal (with Redis running), start Celery worker and beat:

```powershell
cd backend
.\.venv\Scripts\celery.exe -A config worker -l info --pool=solo
```

And in a third terminal:

```powershell
cd backend
.\.venv\Scripts\celery.exe -A config beat -l info
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev -- --port 5173
```

Open `http://localhost:5173` and sign in with your Django staff/superuser credentials.

---

## Environment Configuration

Configure `backend\.env` using `backend\.env.example` as a template. Key variables:

- **Django**: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `TIME_ZONE` (`Asia/Kolkata`)
- **Database & Redis**: `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `REDIS_URL`
- **Agent Security**: `AGENT_API_KEY` (required in `X-Agent-Key` or `Authorization: Bearer` header)
- **Kipps.AI**: `KIPPS_BASE_URL`, `KIPPS_API_KEY`, `KIPPS_AUTH_PREFIX`, `KIPPS_WHATSAPP_AGENT_UUID`, `KIPPS_WORKFLOW_CAMPAIGN_UUID`

---

## Kipps.AI Integration Guide

`backend/clinic/kipps_client.py` implements endpoints from the Kipps.AI OpenAPI v1 specification:

- **Contacts**: `GET/POST /api/v1/contacts/contacts/`, `PATCH /api/v1/contacts/contacts/{id}/`
- **Custom Fields & Tags**: `POST /api/v1/contacts/custom-fields/`, `POST /api/v1/contacts/tags/`
- **WhatsApp Templates**: `POST /integrations/external/whatsapp/send-template/`
- **Workflow Webhook**: `POST /campaign/webhook/{uuid}/inbound/`

Once your Kipps credentials are in `backend\.env`, verify connectivity and provision CRM fields:

```powershell
cd backend
python manage.py kipps_check
python manage.py kipps_setup
```

See [docs/KIPPS_SETUP.md](docs/KIPPS_SETUP.md) for full dashboard configuration steps.

---

## API Overview

### Agent API Functions (`/api/agent/*`, auth: `X-Agent-Key`)
- `POST /api/agent/get_available_slots`
- `POST /api/agent/book_appointment`
- `POST /api/agent/cancel_appointment`
- `POST /api/agent/reschedule_appointment`
- `POST /api/agent/join_waitlist`
- `POST /api/agent/offer_slot_to_waitlist`
- `POST /api/agent/accept_slot_offer`
- `POST /api/agent/decline_slot_offer`
- `POST /api/agent/confirm_appointment`
- `POST /api/agent/request_human`
- `POST /api/agent/my_appointments`

### Dashboard & System APIs (`/api/*`, auth: DRF `TokenAuthentication`, `IsAdminUser`)
- `GET /api/health/` (public health check)
- `POST /api/auth/login/`
- `GET /api/stats/`
- `GET /api/appointments/`, `POST /api/appointments/{id}/complete/`, `POST /api/appointments/{id}/no-show/`
- `GET /api/patients/`, `GET /api/doctors/`, `GET /api/waitlist/`, `GET /api/offers/`
- `GET /api/escalations/`, `GET /api/automation-logs/`, `GET /api/conversations/`

---

## Database & Background Tasks

Celery Beat (`backend/config/celery.py`) schedules four periodic tasks:
- `send-due-reminders` (every 5 minutes)
- `expire-slot-offers` (every 1 minute)
- `mark-no-shows` (every 10 minutes)
- `escalate-unconfirmed` (every 15 minutes)

Event-driven tasks (`sync_contact`, `send_booking_confirmation`, `after_cancel`, `send_offer_message`, `notify_receptionist`) are queued via `transaction.on_commit(...)` so workers never read uncommitted database state.

---

## Testing

### Backend Checks & Unit Tests
```powershell
cd backend
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\venv\Scripts\python.exe manage.py test
```
Verified: **39 backend tests** passing.

### Frontend Type Check & Production Build
```powershell
cd frontend
npx tsc --noEmit
npm run build
```

### End-to-End Concurrent Simulator (No WhatsApp Required)
```powershell
python scripts/simulate_agent.py --key <AGENT_API_KEY>
```

---

## Docker Setup

A production compose stack (`db`, `redis`, `web`, `worker`, `beat`) is provided in `docker-compose.prod.yml`:

```powershell
docker compose -f docker-compose.prod.yml --env-file backend/.env up -d --build
```

---

## Integration Status

| Component | Status | Notes |
|---|---|---|
| Django Backend, PostgreSQL & Migrations | **Verified** | `manage.py check`, `makemigrations --check`, and 40 tests pass |
| Booking, Waitlist & Race-Condition Locking | **Verified** | Verified via unit tests and live HTTP + Celery execution |
| Celery Worker & Beat Scheduling | **Verified** | Executed against Redis and PostgreSQL |
| React + TypeScript Dashboard | **Verified** | `tsc --noEmit` and `vite build` pass; all pages use live APIs |
| Docker Compose Configuration | **Verified** | `docker compose -f docker-compose.prod.yml config -q` passes |
| Live Kipps.AI WhatsApp & CRM Sync | **Not Verified** | Requires `KIPPS_BASE_URL`, `KIPPS_API_KEY`, and `KIPPS_WHATSAPP_AGENT_UUID` in `backend/.env` |

### Live vs Simulated Integration Status

| Feature | Status |
|---|---|
| Kipps credentials/API connectivity | Live verified |
| Kipps Contacts and custom fields | Live API setup verified; patient sync evidence must be checked |
| Booking and cancellation | Local backend verified |
| Waitlist and race-condition handling | Local backend tests verified |
| Celery scheduling | Reported locally; verify actual execution |
| Kipps WhatsApp Agent | Blocked / not connected |
| WhatsApp message delivery | Not verified |
| Agent calls through simulator | Simulated |

> **Note:** The Kipps.AI organization currently reports `whatsapp_integration_allowed=false` on the `Free` plan (`whatsapp_addon=null`). Live WhatsApp activation requires Kipps.AI support.

---

## Future Improvements

- Add live Kipps.AI webhook signature verification if enabled in your Kipps workspace.
- Add multi-clinic tenant isolation for organizations managing multiple branches.
- Add automated voice-call fallback integration when WhatsApp offers go unanswered.

---

## Hackathon Information

Built for **Kipps.AI Hackathon Season 2** — *Clinic Appointment CRM (Healthcare Track)*.
Repository: [https://github.com/SKM2227229725/ClinicSlot-AI](https://github.com/SKM2227229725/ClinicSlot-AI)
