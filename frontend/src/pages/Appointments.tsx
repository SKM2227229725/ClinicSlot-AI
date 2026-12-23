import { FormEvent, useEffect, useState } from "react";
import { api, Appointment, Doctor, SlotOption } from "../api";
import { usePolling } from "../hooks";
import { Badge, Button, Card, ErrorNote, Table, fmt } from "../ui";

const TABS = ["ALL", "BOOKED", "CANCELLED", "COMPLETED", "NO_SHOW"];

export default function Appointments() {
  const [tab, setTab] = useState("ALL");
  const { data, error, refresh } = usePolling<Appointment[]>(() => api.list<Appointment>("appointments", tab === "ALL" ? "" : `status=${tab}`), 5000);
  const [actionError, setActionError] = useState<string | null>(null);
  const [showBook, setShowBook] = useState(false);
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [doctorId, setDoctorId] = useState<number>(0);
  const [date, setDate] = useState(() => {
    const d = new Date();
    if (d.getHours() >= 19) d.setDate(d.getDate() + 1);
    return d.toISOString().slice(0, 10);
  });
  const [slots, setSlots] = useState<SlotOption[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [slotStart, setSlotStart] = useState("");
  const [patientName, setPatientName] = useState("");
  const [patientPhone, setPatientPhone] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [confirmedMsg, setConfirmedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!showBook) return;
    api.list<Doctor>("doctors").then((docs) => {
      setDoctors(docs);
      if (docs.length && !doctorId) setDoctorId(docs[0].id);
    }).catch((e) => setActionError(e instanceof Error ? e.message : "Failed to load doctors"));
  }, [showBook]);

  useEffect(() => {
    if (!showBook || !doctorId || !date) return;
    setLoadingSlots(true);
    setActionError(null);
    setSlots([]);
    setSlotStart("");
    api.doctorSlots(doctorId, date).then((s) => {
      setSlots(s);
      if (s.length) setSlotStart(s[0].start);
    }).catch((e) => setActionError(e instanceof Error ? e.message : "Failed to load slots"))
      .finally(() => setLoadingSlots(false));
  }, [showBook, doctorId, date]);

  async function act(id: number, action: string) {
    try {
      setActionError(null);
      await api.act("appointments", id, action);
      refresh();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Action failed");
    }
  }

  async function submitBooking(e: FormEvent) {
    e.preventDefault();
    if (!patientPhone.trim() || !doctorId || !slotStart) {
      setActionError("Patient phone, doctor, and time slot are required.");
      return;
    }
    try {
      setSubmitting(true);
      setActionError(null);
      const created = await api.bookAppointment({
        patient_name: patientName.trim(),
        patient_phone: patientPhone.trim(),
        doctor_id: doctorId,
        slot_start: slotStart,
      });
      setConfirmedMsg(`Appointment #${created.id} booked for ${created.patient_name || created.patient_phone} with Dr. ${created.doctor_name}.`);
      setPatientName("");
      setPatientPhone("");
      setShowBook(false);
      refresh();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Booking failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-xl font-bold tracking-tight">Appointments</h1>
        <Button onClick={() => { setShowBook((v) => !v); setConfirmedMsg(null); setActionError(null); }}>
          {showBook ? "Close" : "Book Appointment"}
        </Button>
      </div>
      <ErrorNote message={error ?? actionError} />
      {confirmedMsg && (
        <div className="mb-3 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{confirmedMsg}</div>
      )}
      {showBook && (
        <Card className="mb-4 p-4">
          <h2 className="mb-3 text-sm font-semibold">New Appointment</h2>
          <form onSubmit={submitBooking} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <input value={patientName} onChange={(e) => setPatientName(e.target.value)} placeholder="Patient name"
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <input value={patientPhone} onChange={(e) => setPatientPhone(e.target.value)} placeholder="Phone (+91...)" required
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <select value={doctorId} onChange={(e) => setDoctorId(Number(e.target.value))}
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm">
              {doctors.length === 0 && <option value={0}>No doctors available</option>}
              {doctors.map((d) => <option key={d.id} value={d.id}>Dr. {d.name} ({d.speciality || "General"})</option>)}
            </select>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)}
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <div className="sm:col-span-2 lg:col-span-5">
              <p className="mb-1.5 text-xs font-medium text-muted">Available Time Slots</p>
              {loadingSlots && <p className="text-sm text-muted">Loading slots...</p>}
              {!loadingSlots && slots.length === 0 && <p className="text-sm text-muted">No free slots for this date.</p>}
              <div className="flex flex-wrap gap-2">
                {slots.map((s) => (
                  <button key={s.start} type="button" onClick={() => setSlotStart(s.start)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${slotStart === s.start ? "border-brand bg-brand text-white" : "border-line bg-paper text-ink hover:border-brand"}`}>
                    {s.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="sm:col-span-2 lg:col-span-5">
              <button disabled={submitting || !slotStart} type="submit"
                className="rounded bg-brand px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">
                {submitting ? "Booking..." : "Confirm Booking"}
              </button>
            </div>
          </form>
        </Card>
      )}
      <div className="mb-3 flex gap-1">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)} className={`rounded px-3 py-1 text-sm ${tab === t ? "bg-brand text-white" : "bg-card text-muted border border-line hover:text-ink"}`}>{t.replace("_", " ")}</button>
        ))}
      </div>
      <Card>
        <Table rows={data} empty="No appointments in this view." cols={[
          { head: "When", cell: (a) => fmt.when(a.start_at) },
          { head: "Patient", cell: (a) => <>{a.patient_name || "Patient"}<span className="block text-xs text-muted">{a.patient_phone}</span></> },
          { head: "Doctor", cell: (a) => `Dr. ${a.doctor_name}` },
          { head: "Status", cell: (a) => <Badge value={a.status} /> },
          { head: "Reminder", cell: (a) => (a.reminder_sent_at ? fmt.when(a.reminder_sent_at) : "–") },
          { head: "Source", cell: (a) => a.source.replace("_", " ") },
          { head: "", cell: (a) => a.status === "BOOKED" && (
            <div className="flex gap-1.5">
              <Button onClick={() => act(a.id, "complete")}>Mark done</Button>
              <Button onClick={() => act(a.id, "no-show")}>No-show</Button>
              <Button tone="danger" onClick={() => act(a.id, "cancel")}>Cancel</Button>
            </div>
          ) },
        ]} />
      </Card>
    </div>
  );
}
