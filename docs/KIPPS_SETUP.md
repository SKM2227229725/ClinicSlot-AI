# Kipps dashboard setup (do this once, ~45 minutes)

Everything the **code** needs from Kipps is in `backend/.env`. Everything the **dashboard** needs is below.
Items marked **VERIFY** are not documented in the Kipps API spec, so check them in your account before relying on them.

## 0. Public URL for your backend (Kipps must reach it)

```powershell
# terminal 3, any folder
cloudflared tunnel --url http://127.0.0.1:8000
```
Copy the `https://xxxx.trycloudflare.com` URL. Use it as `<BACKEND_URL>` below. (It changes each run; for the demo day, deploy instead.)

## 1. Developers page -> `.env`

| Kipps dashboard | backend/.env |
|---|---|
| Base URL of the public API | `KIPPS_BASE_URL` (**VERIFY**: not in the spec) |
| API key | `KIPPS_API_KEY` |
| WhatsApp agent UUID (Agent list -> your WhatsApp agent) | `KIPPS_WHATSAPP_AGENT_UUID` |

Then run `python manage.py kipps_check`. It makes one read-only call:
- `401/403` -> set `KIPPS_AUTH_PREFIX=Bearer ` (with the trailing space) and retry. **VERIFY** the exact format.
- `404` -> `KIPPS_BASE_URL` is wrong (try with/without a trailing `/api`).

Then run `python manage.py kipps_setup` to create the custom fields (Stage, Next Appointment, Doctor, Appointment Status) and tags in Kipps Contacts.
**VERIFY** in Contacts that the fields exist, and that the value written under the key `Stage` shows on the contact. If Kipps has a native pipeline/stage UI, tell the Kipps team that the API spec has no stage endpoint, and ask which field to write.

## 2. Create the WhatsApp templates (Kipps -> your WhatsApp agent -> Templates)

Category: **Utility**. Variables are positional, in exactly this order (the backend sends them as a list). Template names must match `.env`.
**VERIFY**: that `parameters` as a plain ordered list is what `send-template` expects. If a test send shows empty variables, check `GET /integrations/external/whatsapp/template-fields/` for the field names and tell me; it is a one-function change in `kipps_client.send_template`.

| Name | Body |
|---|---|
| `clinicslot_booking_confirmed` | Hi {{1}}, your appointment with Dr. {{2}} is confirmed for {{3}}. Reply CANCEL or RESCHEDULE any time. |
| `clinicslot_reminder` | Hi {{1}}, reminder: you have an appointment with Dr. {{2}} on {{3}}. Reply YES to confirm, or tell us if you need another time. |
| `clinicslot_slot_offer` | Hi {{1}}, a slot just opened with Dr. {{2}} on {{3}}. Reply YES to book it. We are holding it for {{4}} minutes. |
| `clinicslot_cancelled` | Hi {{1}}, your appointment with Dr. {{2}} on {{3}} is cancelled. Reply here any time to book another slot. |
| `clinicslot_noshow_rebook` | Hi {{1}}, we missed you for your appointment with Dr. {{2}} on {{3}}. Tell us a day that suits you and we will rebook. |
| `clinicslot_staff_alert` | Clinic alert: {{1}} - {{2}} ({{3}}). {{4}} |

**Submit these on day one**: approval time is not under your control. If one is rejected, reword it and resubmit; do not wait.

## 3. WhatsApp agent -> API Functions

Add these as API Functions (**VERIFY**: that the WhatsApp agent has an API Functions section and which auth/header options it offers).
For every function: method `POST`, URL `<BACKEND_URL>/api/agent/<name>`, header `X-Agent-Key: <AGENT_API_KEY from backend/.env>`, JSON body.
If the UI only allows `Authorization`, set `Authorization: Bearer <AGENT_API_KEY>`; the backend accepts both.

Kipps may limit how many functions an agent can have on some plans. The five that matter for the demo are marked **core**.

| Function (`<name>`) | Body fields (all strings) | When the agent calls it |
|---|---|---|
| `get_available_slots` **core** | `phone`, `doctor`, `date_phrase`, `time_phrase` | Patient asks what is free |
| `book_appointment` **core** | `phone`, `name`, `doctor`, `date_phrase`, `time_phrase`, `slot_start` | Patient has chosen a slot |
| `cancel_appointment` **core** | `phone`, `appointment_id`, `date_phrase` | Patient cancels |
| `reschedule_appointment` | `phone`, `appointment_id`, `new_date_phrase`, `new_time_phrase`, `new_slot_start` | Patient moves a booking |
| `join_waitlist` **core** | `phone`, `name`, `doctor`, `date_phrase`, `part_of_day` | Nothing free, patient wants to wait |
| `accept_slot_offer` **core** | `phone` | Patient says yes to a slot offer |
| `decline_slot_offer` | `phone` | Patient says no |
| `confirm_appointment` | `phone`, `appointment_id` | Patient replies YES to the reminder |
| `request_human` | `phone`, `name`, `reason`, `summary` | Emergency, complaint, doctor change, stuck |
| `my_appointments` | `phone` | Patient asks "meri appointment kab hai" |

**Phone number (VERIFY)**: the agent must send the patient's WhatsApp number. Check whether Kipps exposes it to the function as a variable. If it does not, the agent instructions below make it ask for the number once.

## 4. WhatsApp agent instructions (paste into the agent prompt)

```
You are the WhatsApp assistant of Sehat Care Clinic. You only handle appointments: book, cancel, reschedule, waitlist, confirm and status. You never give medical advice, diagnosis or medicine suggestions.

Language: reply in the language the patient uses (English, Hindi in Roman script, or Hinglish). Keep replies short and polite.

Golden rule: you do not know whether anything happened until a function tells you. Only say an appointment is booked, cancelled, moved or confirmed if the function returned "success": true. If "success" is false, tell the patient in simple words what the "message" says and offer the next step. Never guess a date or a slot.

Dates: never compute dates yourself. Pass what the patient said, unchanged, in date_phrase and time_phrase (for example date_phrase = "kal nahi, Saturday", time_phrase = "subah"). The backend resolves them.

Booking flow:
1. Find out the doctor or speciality, the day and roughly when. Ask only for what is missing.
2. Call get_available_slots (or book_appointment directly if the patient gave an exact time).
3. If a function returns code NEED_SLOT_CHOICE or lists slots, show at most 4 options and ask the patient to pick. When they pick, call book_appointment with slot_start set to the "start" value of that slot.
4. If code is SLOT_TAKEN, NO_SLOTS or TIME_NOT_AVAILABLE, offer the alternatives from the response. If nothing suits, offer the waitlist and call join_waitlist.
5. Always include the patient's name and phone number. If you do not have the phone number from the chat, ask for it once.

Slot offers: a patient may reply "yes", "haan", "book kar do" to a message offering a freed slot. Then call accept_slot_offer. If they say no, call decline_slot_offer. If the function says the slot was taken, apologise briefly and offer the alternatives.

Reminders: if the patient replies yes/ok/confirm to a reminder, call confirm_appointment.

Call request_human immediately (and then tell the patient a staff member will contact them) when: the patient describes an emergency or severe symptoms (also tell them to call their doctor or local emergency number), is angry or complaining, asks to change doctor, asks about payments or reports, asks something outside appointments, or a function fails twice in a row. Put a one-line summary in "summary".
```

## 5. Optional extras (only after the core loop works)

- **Workflow Builder (campaign with an API/Webhook trigger)**: set `KIPPS_WORKFLOW_CAMPAIGN_UUID` and use `kipps_client.trigger_workflow(...)` to start a voice-fallback step when a reminder gets no reply. Not required by the code.
- **Voice fallback (bonus)**: reuse your VyaparMitra voice agent for patients who do not answer the reminder.
- **Kipps Inbox / Live Agents**: for human takeover of a chat. The backend alert to the receptionist works without it.
