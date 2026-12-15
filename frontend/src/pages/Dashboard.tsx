import { api, Appointment, LogRow, Offer, Stats } from "../api";
import { usePolling, useNow } from "../hooks";
import { Badge, Card, ErrorNote, Table, fmt } from "../ui";

function Stat({ label, value, note, tone }: { label: string; value: string | number; note?: string; tone?: string }) {
  return (
    <div className="rounded-lg border border-line bg-card px-4 py-3">
      <p className="text-xs text-muted">{label}</p>
      <p className={`mt-1 text-2xl font-bold tracking-tight ${tone ?? ""}`}>{value}</p>
      {note && <p className="mt-0.5 text-xs text-muted">{note}</p>}
    </div>
  );
}

function Countdown({ to }: { to: string }) {
  const left = Math.max(0, Math.floor((new Date(to).getTime() - useNow()) / 1000));
  return <span className="tabular-nums">{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</span>;
}

export default function Dashboard() {
  const stats = usePolling<Stats>(() => api.stats());
  const offers = usePolling<Offer[]>(() => api.list<Offer>("offers"), 3000);
  const upcoming = usePolling<Appointment[]>(() => api.list<Appointment>("appointments", "status=BOOKED"));
  const logs = usePolling<LogRow[]>(() => api.list<LogRow>("automation-logs"));
  const s = stats.data;
  const live = offers.data?.filter((o) => o.status === "OFFERED" && new Date(o.expires_at).getTime() > Date.now()) ?? null;

  return (
    <div>
      <h1 className="mb-1 text-xl font-bold tracking-tight">Today at the clinic</h1>
      <p className="mb-5 text-sm text-muted">Cancelled slots are offered to the waitlist automatically. This page refreshes on its own.</p>
      <ErrorNote message={stats.error} />

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Booked today" value={s?.today ?? "–"} note={`${s?.upcoming ?? 0} upcoming in total`} />
        <Stat label="Cancelled, last 7 days" value={s?.cancelled_7d ?? "–"} />
        <Stat label="Slots recovered" value={s?.slots_recovered_7d ?? "–"} note={`${s?.recovery_rate_7d ?? 0}% of cancellations`} tone="text-brand" />
        <Stat label="On the waitlist" value={s?.waiting ?? "–"} />
        <Stat label="Need a human" value={s?.open_escalations ?? "–"} tone={s?.open_escalations ? "text-alert" : ""} />
      </div>

      <div className="grid gap-5 lg:grid-cols-5">
        <Card title="Slot offers in flight" className="lg:col-span-3" aside={<span className="text-xs text-muted">{live?.length ?? 0} open</span>}>
          <Table rows={live} empty="No offers right now. When a patient cancels, the freed slot appears here." cols={[
            { head: "Patient", cell: (o) => o.patient_name || "Patient" },
            { head: "Slot", cell: (o) => <>{fmt.when(o.start_at)}<span className="block text-xs text-muted">Dr. {o.doctor_name}</span></> },
            { head: "Expires in", cell: (o) => <span className="font-semibold text-amber"><Countdown to={o.expires_at} /></span> },
          ]} />
        </Card>
        <Card title="Journey stages (synced to Kipps Contacts)" className="lg:col-span-2">
          <ul className="divide-y divide-line">
            {s && Object.entries(s.stages).map(([stage, n]) => (
              <li key={stage} className="flex items-center justify-between px-4 py-2 text-sm"><Badge value={stage} /><span className="font-semibold">{n}</span></li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card title="Next appointments">
          <Table rows={upcoming.data?.slice().reverse().slice(0, 6) ?? null} empty="No upcoming appointments." cols={[
            { head: "When", cell: (a) => fmt.when(a.start_at) },
            { head: "Patient", cell: (a) => a.patient_name || a.patient_phone },
            { head: "Confirmed", cell: (a) => (a.confirmed_at ? <Badge value="Yes" tone="brand" /> : <Badge value="Pending" tone="amber" />) },
          ]} />
        </Card>
        <Card title="Latest automations">
          <Table rows={logs.data?.slice(0, 6) ?? null} cols={[
            { head: "Time", cell: (l) => fmt.time(l.created_at) },
            { head: "Action", cell: (l) => l.kind.replace(/_/g, " ").toLowerCase() },
            { head: "Result", cell: (l) => <Badge value={l.result} /> },
          ]} />
        </Card>
      </div>
    </div>
  );
}
