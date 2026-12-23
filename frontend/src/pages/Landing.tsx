import { Link } from "react-router-dom";

export default function Landing() {
  return (
    <div className="min-h-screen bg-white text-slate-900 flex flex-col">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-sm font-bold text-white">C</span>
            <span className="text-lg font-bold tracking-tight text-slate-900">ClinicSlot AI</span>
          </Link>
          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex">
            <a href="#services" className="hover:text-teal-700">Specialties</a>
            <a href="#how-it-works" className="hover:text-teal-700">How It Works</a>
            <Link to="/login" className="hover:text-teal-700">Staff Console</Link>
          </nav>
          <Link to="/login"
            className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-teal-700">
            Book Appointment
          </Link>
        </div>
      </header>

      <main className="flex-1">
        <section className="bg-gradient-to-b from-teal-50/70 to-white px-4 py-16 sm:px-6 sm:py-24">
          <div className="mx-auto max-w-4xl text-center">
            <span className="inline-block rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-teal-800">
              Smart Clinic Scheduling
            </span>
            <h1 className="mt-4 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
              Your Health, Our Priority
            </h1>
            <p className="mx-auto mt-4 max-w-2xl text-base text-slate-600 sm:text-lg">
              Book doctor consultations effortlessly, receive timely appointment reminders, and get instant notifications when earlier cancelled slots open up.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link to="/login"
                className="rounded-lg bg-teal-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-teal-700">
                Book Appointment
              </Link>
              <a href="#how-it-works"
                className="rounded-lg border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
                See How It Works
              </a>
            </div>
          </div>
        </section>

        <section id="services" className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
          <h2 className="text-center text-2xl font-bold tracking-tight text-slate-900">Core Clinic Services</h2>
          <p className="mt-2 text-center text-sm text-slate-600">Streamlined scheduling across consultations and follow-ups.</p>
          <div className="mt-8 grid gap-5 sm:grid-cols-3">
            {[
              ["General Consultation", "Same-day and scheduled outpatient visits with real-time slot availability."],
              ["Specialist Care", "Dedicated time-slot management tailored to each doctor's consultation duration."],
              ["Priority Waitlist", "Automatic slot offers when another patient cancels, so no care time is wasted."],
            ].map(([title, desc]) => (
              <div key={title} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h3 className="text-base font-semibold text-slate-900">{title}</h3>
                <p className="mt-2 text-sm text-slate-600">{desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="border-t border-slate-100 bg-slate-50/70 px-4 py-14 sm:px-6">
          <div className="mx-auto max-w-6xl">
            <h2 className="text-center text-2xl font-bold tracking-tight text-slate-900">3-Step Appointment Process</h2>
            <div className="mt-8 grid gap-6 sm:grid-cols-3">
              {[
                ["1", "Choose Doctor & Slot", "Pick your preferred doctor, date, and an available time slot."],
                ["2", "Instant Confirmation", "Your booking is locked atomically in PostgreSQL to prevent double-booking."],
                ["3", "Reminders & Recovery", "Receive automated reminders and instant waitlist offers if earlier slots open."],
              ].map(([num, title, desc]) => (
                <div key={num} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-teal-600 text-xs font-bold text-white">{num}</span>
                  <h3 className="mt-3 text-base font-semibold text-slate-900">{title}</h3>
                  <p className="mt-1.5 text-sm text-slate-600">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="bg-slate-900 text-slate-300">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:grid-cols-3 sm:px-6">
          <div>
            <p className="text-base font-bold text-white">ClinicSlot AI</p>
            <p className="mt-2 text-sm text-slate-400">
              Healthcare appointment CRM and automated cancelled-slot recovery platform.
            </p>
          </div>
          <div>
            <p className="text-sm font-semibold text-white">Quick Links</p>
            <ul className="mt-2 space-y-1.5 text-sm">
              <li><Link to="/login" className="hover:text-white">Book Appointment</Link></li>
              <li><Link to="/login" className="hover:text-white">Doctors & Schedule</Link></li>
              <li><Link to="/login" className="hover:text-white">Receptionist Console</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-sm font-semibold text-white">Legal</p>
            <ul className="mt-2 space-y-1.5 text-sm">
              <li><Link to="/privacy" className="hover:text-white">Privacy Policy</Link></li>
              <li><Link to="/terms" className="hover:text-white">Terms of Service</Link></li>
            </ul>
          </div>
        </div>
        <div className="border-t border-slate-800 px-4 py-4 text-center text-xs text-slate-500">
          © 2026 ClinicSlot AI. All rights reserved.
        </div>
      </footer>
    </div>
  );
}
