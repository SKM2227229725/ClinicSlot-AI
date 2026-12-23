# Screenshot Guide

Capture these screenshots before submitting to the hackathon:

1. **Dashboard**: Overview page showing appointment stats, recovery rate, and stage counts.
2. **Appointment List**: Appointments view showing booked, completed, and cancelled slots.
3. **Waitlist Offer and Countdown**: Waitlist & Offers view showing an active `OFFERED` slot with its expiration time.
4. **Automation Activity Log**: Activity & Automation view showing `CRM_SYNC`, `REMINDER` (`SKIPPED` when WhatsApp is disconnected), and `SLOT_OFFER` entries.
5. **Kipps Contacts**: Kipps.AI Contacts page showing a synced contact with custom fields (`Stage`, `Next Appointment`, `Doctor`, `Appointment Status`) and tags (`clinicslot`, `stage-*`).
6. **Kipps Organization WhatsApp Status**: Kipps.AI Integrations / Organization view showing `whatsapp_integration_allowed: false` (or `Connected` once enabled by Kipps support).
7. **Test Output**: Terminal output of `python manage.py test clinic` (40 tests passing).
8. **Simulator Output**: Terminal output of `python scripts/simulate_agent.py --key <AGENT_API_KEY>` showing concurrent `BOOKED` vs `SLOT_TAKEN`.
