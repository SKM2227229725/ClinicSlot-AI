# Kipps.AI Integration Reference

## Verified Capabilities
- **Authentication**: `Authorization: Api-Key <KIPPS_API_KEY>` (`GET /test/` -> `200 OK`).
- **Contacts CRM**: `GET/POST /api/v1/contacts/contacts/`, `PATCH /api/v1/contacts/contacts/{id}/` with duplicate prevention (`find_contact`).
- **Custom Fields & Tags**: `Stage`, `Next Appointment`, `Doctor`, `Appointment Status`, plus `clinicslot`, `on-waitlist`, and `stage-*` tags.
- **WhatsApp Add-on & Number**: `whatsapp_integration_allowed: true`, active add-on until `2027-01-22`, `whatsapp-user` `id: 214` (`+91 91199 47743`, Phone Number ID `102256532969476`, WABA `100900413107301`).

## External Blocker (Pending Kipps Support)
- `GET /integrations/external/whatsapp/agents/` returns `[]`.
- Clicking **Create WhatsApp Agent** in Kipps.AI redirects to the setup page.
- No public Kipps OpenAPI v1 endpoint exists to create or link a WhatsApp Agent.
- **Workaround / Guard**: `backend/clinic/automation.py` checks `settings.KIPPS_WHATSAPP_AGENT_UUID` and logs `SKIPPED` (`WhatsApp channel not connected`) rather than failing or faking delivery.
