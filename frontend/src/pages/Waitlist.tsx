import { api, Offer, WaitlistRow } from "../api";
import { usePolling } from "../hooks";
import { Badge, Card, ErrorNote, Table, fmt } from "../ui";

export default function Waitlist() {
  const wl = usePolling<WaitlistRow[]>(() => api.list<WaitlistRow>("waitlist"), 4000);
  const offers = usePolling<Offer[]>(() => api.list<Offer>("offers"), 4000);
  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold tracking-tight">Waitlist & offers</h1>
      <ErrorNote message={wl.error ?? offers.error} />
      <Card title="Waiting patients">
        <Table rows={wl.data} empty="Nobody is waiting." cols={[
          { head: "Patient", cell: (w) => <>{w.patient_name || "Patient"}<span className="block text-xs text-muted">{w.patient_phone}</span></> },
          { head: "Doctor", cell: (w) => `Dr. ${w.doctor_name}` },
          { head: "Wants", cell: (w) => `${fmt.date(w.date_from)}${w.date_to !== w.date_from ? " – " + fmt.date(w.date_to) : ""}, ${w.part_of_day}` },
          { head: "Status", cell: (w) => <Badge value={w.status} /> },
        ]} />
      </Card>
      <Card title="Offer history">
        <Table rows={offers.data} empty="No offers have been sent yet." cols={[
          { head: "Offered", cell: (o) => fmt.when(o.offered_at) },
          { head: "Patient", cell: (o) => o.patient_name || "Patient" },
          { head: "Slot", cell: (o) => <>{fmt.when(o.start_at)}<span className="block text-xs text-muted">Dr. {o.doctor_name}</span></> },
          { head: "Outcome", cell: (o) => <Badge value={o.status} /> },
        ]} />
      </Card>
    </div>
  );
}
