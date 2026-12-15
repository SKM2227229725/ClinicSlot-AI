import { useState } from "react";
import { api, Appointment } from "../api";
import { usePolling } from "../hooks";
import { Badge, Button, Card, ErrorNote, Table, fmt } from "../ui";

const TABS = ["ALL", "BOOKED", "CANCELLED", "COMPLETED", "NO_SHOW"];

export default function Appointments() {
  const [tab, setTab] = useState("ALL");
  const { data, error, refresh } = usePolling<Appointment[]>(() => api.list<Appointment>("appointments", tab === "ALL" ? "" : `status=${tab}`), 5000);
  const [actionError, setActionError] = useState<string | null>(null);

  async function act(id: number, action: string) {
    try {
      setActionError(null);
      await api.act("appointments", id, action);
      refresh();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Action failed");
    }
  }

  return (
    <div>
      <h1 className="mb-4 text-xl font-bold tracking-tight">Appointments</h1>
      <ErrorNote message={error ?? actionError} />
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
