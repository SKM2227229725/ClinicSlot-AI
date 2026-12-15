import { api, Patient } from "../api";
import { usePolling } from "../hooks";
import { Badge, Card, ErrorNote, Table, fmt } from "../ui";

export default function Patients() {
  const { data, error } = usePolling<Patient[]>(() => api.list<Patient>("patients"), 8000);
  return (
    <div>
      <h1 className="mb-4 text-xl font-bold tracking-tight">Patients</h1>
      <ErrorNote message={error} />
      <Card>
        <Table rows={data} empty="No patients yet. They appear when someone messages the clinic on WhatsApp." cols={[
          { head: "Patient", cell: (p) => <>{p.name || "Unnamed"}<span className="block text-xs text-muted">{p.phone}</span></> },
          { head: "Journey stage", cell: (p) => <Badge value={p.stage} /> },
          { head: "Appointments", cell: (p) => p.appointments_count },
          { head: "Kipps Contacts", cell: (p) => (p.last_crm_sync_at ? <span className="text-brand">Synced {fmt.when(p.last_crm_sync_at)}</span> : <span className="text-muted">Not synced</span>) },
        ]} />
      </Card>
    </div>
  );
}
