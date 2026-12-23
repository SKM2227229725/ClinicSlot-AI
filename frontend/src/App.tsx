import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { auth } from "./api";
import Login from "./pages/Login";
import Landing from "./pages/Landing";
import { PrivacyPolicy, TermsOfService } from "./pages/Legal";
import Dashboard from "./pages/Dashboard";
import Appointments from "./pages/Appointments";
import Patients from "./pages/Patients";
import Doctors from "./pages/Doctors";
import Waitlist from "./pages/Waitlist";
import Activity from "./pages/Activity";

const NAV = [
  ["/", "Dashboard"], ["/appointments", "Appointments"], ["/waitlist", "Waitlist & offers"],
  ["/patients", "Patients"], ["/doctors", "Doctors"], ["/activity", "Activity & automation"],
] as const;

export default function App() {
  const [token, setToken] = useState(auth.get());
  useEffect(() => {
    const out = () => setToken(null);
    window.addEventListener("clinicslot-logout", out);
    return () => window.removeEventListener("clinicslot-logout", out);
  }, []);

  if (!token) {
    return (
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login onLogin={(t) => { auth.set(t); setToken(t); }} />} />
        <Route path="/privacy" element={<PrivacyPolicy />} />
        <Route path="/terms" element={<TermsOfService />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    );
  }

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-56 shrink-0 flex-col border-r border-line bg-card px-3 py-5">
        <div className="px-2 pb-6">
          <p className="text-base font-bold tracking-tight">ClinicSlot AI</p>
          <p className="text-xs text-muted">Reception console</p>
        </div>
        <nav className="flex flex-col gap-0.5">
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) => `rounded px-2.5 py-1.5 text-sm ${isActive ? "bg-brand-soft font-semibold text-brand" : "text-muted hover:bg-paper hover:text-ink"}`}>
              {label}
            </NavLink>
          ))}
        </nav>
        <button onClick={() => { auth.clear(); setToken(null); }} className="mt-auto rounded px-2.5 py-1.5 text-left text-sm text-muted hover:bg-paper">Sign out</button>
      </aside>
      <main className="min-w-0 flex-1 px-8 py-6">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/appointments" element={<Appointments />} />
          <Route path="/waitlist" element={<Waitlist />} />
          <Route path="/patients" element={<Patients />} />
          <Route path="/doctors" element={<Doctors />} />
          <Route path="/activity" element={<Activity />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
