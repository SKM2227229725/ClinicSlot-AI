# ClinicSlot AI

**WhatsApp-Powered Clinic Appointment Management & Smart Slot Recovery**

ClinicSlot AI automates clinic appointments through WhatsApp using Kipps.AI, Django REST Framework, and PostgreSQL. Its core capability is automatically recovering cancelled appointment slots by offering them to waitlisted patients.

## Architecture

```mermaid
flowchart TD
    A[Patient - WhatsApp] <--> B[Kipps.AI Agent]
    B <-->|API Functions| C[Django REST API]
    C <--> D[(PostgreSQL)]
    C <--> E[Kipps Contacts CRM]
    C --> F[Celery Scheduler]
    F --> G[Reminders & Waitlist Recovery]
    C <--> H[React Dashboard]
```

## Core Features

- WhatsApp-based appointment booking, cancellation and rescheduling.
- Automatic cancelled-slot recovery through patient waitlists.
- Race-safe booking with database transactions and row-level locking.
- Automated reminders and follow-up notifications.
- Kipps.AI contact synchronization with tags and custom fields.
- Staff dashboard for appointments, patients, doctors and waitlists.
- Hindi, English and Hinglish date/time handling.

## Tech Stack

| Component | Technology |
|---|---|
| Backend | Python, Django, DRF |
| Frontend | React, TypeScript, Tailwind CSS |
| Database | PostgreSQL |
| AI & WhatsApp | Kipps.AI |
| CRM | Kipps Contacts |
| Background Jobs | Celery, Redis |

## Quick Start

```powershell
git clone https://github.com/SKM2227229725/ClinicSlot-AI.git
cd ClinicSlot-AI/backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env
python manage.py migrate
python manage.py runserver
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Configure database and API credentials in `.env`. See `docs/KIPPS_SETUP.md` for integration instructions.

## Testing

```powershell
python manage.py test clinic
```

**39 backend tests** covering booking, concurrency, waitlist recovery, idempotency and scheduling.

## Integration Status

Kipps live-account integration and WhatsApp delivery require final verification. Voice fallback and native Inbox handoff are not implemented.

---

**The Idea:** Turn cancelled appointments into new booking opportunities — automatically.

**Built for Kipps.AI Hackathon Season 2 | WhatsApp + AI**

**Repository:** [SKM2227229725/ClinicSlot-AI](https://github.com/SKM2227229725/ClinicSlot-AI)