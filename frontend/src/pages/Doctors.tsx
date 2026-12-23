import { FormEvent, useState } from "react";
import { api, Doctor } from "../api";
import { usePolling } from "../hooks";
import { Button, Card, ErrorNote, Table } from "../ui";

export default function Doctors() {
  const { data, error, refresh } = usePolling<Doctor[]>(() => api.list<Doctor>("doctors"), 30000);
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [speciality, setSpeciality] = useState("");
  const [slotMinutes, setSlotMinutes] = useState(20);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Doctor name is required.");
      return;
    }
    try {
      setSaving(true);
      setFormError(null);
      await api.createDoctor({ name: name.trim(), speciality: speciality.trim(), slot_minutes: slotMinutes });
      setName("");
      setSpeciality("");
      setShowAdd(false);
      refresh();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create doctor");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="mb-1 flex items-center justify-between">
        <h1 className="text-xl font-bold tracking-tight">Doctors</h1>
        <Button onClick={() => { setShowAdd((v) => !v); setFormError(null); }}>{showAdd ? "Close" : "Add Doctor"}</Button>
      </div>
      <p className="mb-4 text-sm text-muted">New doctors get Mon–Sat 09:00–13:00 & 16:00–20:00 hours automatically; customize in Django admin (/admin).</p>
      <ErrorNote message={error ?? formError} />
      {showAdd && (
        <Card className="mb-4 p-4">
          <form onSubmit={submit} className="grid gap-3 sm:grid-cols-4">
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Doctor name (e.g. Anita Sharma)" required
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <input value={speciality} onChange={(e) => setSpeciality(e.target.value)} placeholder="Speciality (e.g. General)"
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <input type="number" min={5} max={120} value={slotMinutes} onChange={(e) => setSlotMinutes(Number(e.target.value))}
              className="rounded border border-line bg-paper px-2.5 py-1.5 text-sm" />
            <button disabled={saving} type="submit"
              className="rounded bg-brand px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">
              {saving ? "Saving..." : "Save Doctor"}
            </button>
          </form>
        </Card>
      )}
      <Card>
        <Table rows={data} empty="No doctors configured yet. Click Add Doctor above." cols={[
          { head: "Doctor", cell: (d) => <>Dr. {d.name}<span className="block text-xs text-muted">{d.speciality}</span></> },
          { head: "Clinic", cell: (d) => d.clinic_name },
          { head: "Slot length", cell: (d) => `${d.slot_minutes} min` },
          { head: "Hours", cell: (d) => <span className="text-xs text-muted">{d.hours.join(" · ")}</span> },
        ]} />
      </Card>
    </div>
  );
}
