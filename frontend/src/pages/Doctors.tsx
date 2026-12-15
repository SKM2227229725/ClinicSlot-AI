import { api, Doctor } from "../api";
import { usePolling } from "../hooks";
import { Card, ErrorNote, Table } from "../ui";

export default function Doctors() {
  const { data, error } = usePolling<Doctor[]>(() => api.list<Doctor>("doctors"), 30000);
  return (
    <div>
      <h1 className="mb-1 text-xl font-bold tracking-tight">Doctors</h1>
      <p className="mb-4 text-sm text-muted">Working hours are edited in the Django admin (/admin) for now.</p>
      <ErrorNote message={error} />
      <Card>
        <Table rows={data} cols={[
          { head: "Doctor", cell: (d) => <>Dr. {d.name}<span className="block text-xs text-muted">{d.speciality}</span></> },
          { head: "Clinic", cell: (d) => d.clinic_name },
          { head: "Slot length", cell: (d) => `${d.slot_minutes} min` },
          { head: "Hours", cell: (d) => <span className="text-xs text-muted">{d.hours.join(" · ")}</span> },
        ]} />
      </Card>
    </div>
  );
}
