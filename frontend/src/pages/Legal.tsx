import { Link } from "react-router-dom";

export function PrivacyPolicy() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 text-slate-800">
      <Link to="/" className="text-sm font-medium text-teal-700 hover:underline">← Back to Home</Link>
      <h1 className="mt-4 text-2xl font-bold">Privacy Policy</h1>
      <p className="mt-3 text-sm text-slate-600">
        ClinicSlot AI stores patient names, phone numbers, and appointment records solely to manage clinic bookings, waitlist offers, and appointment reminders.
      </p>
    </div>
  );
}

export function TermsOfService() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 text-slate-800">
      <Link to="/" className="text-sm font-medium text-teal-700 hover:underline">← Back to Home</Link>
      <h1 className="mt-4 text-2xl font-bold">Terms of Service</h1>
      <p className="mt-3 text-sm text-slate-600">
        Appointments are subject to doctor availability. Cancelled slots may be automatically offered to waitlisted patients on a first-come, first-served basis.
      </p>
    </div>
  );
}
