import { useState } from "react";
import { api, Call, Escalation, LogRow } from "../api";
import { usePolling } from "../hooks";
import { Badge, Button, Card, ErrorNote, Table, fmt } from "../ui";

export default function Activity() {
  const [tab, setTab] = useState<"esc" | "auto" | "calls">("esc");
  const esc = usePolling<Escalation[]>(() => api.list<Escalation>("escalations"), 4000);
  const logs = usePolling<LogRow[]>(() => api.list<LogRow>("automation-logs"), 4000);
  const calls = usePolling<Call[]>(() => api.list<Call>("conversations"), 4000);
  const tabs = [["esc", `Escalations${esc.data ? ` (${esc.data.filter((e) => e.status === "OPEN").length} open)` : ""}`], ["auto", "Automation log"], ["calls", "Agent calls"]] as const;

  return (
    <div>
      <h1 className="mb-1 text-xl font-bold tracking-tight">Activity & automation</h1>
      <p className="mb-4 text-sm text-muted">Every reminder, offer, CRM sync and agent call, including the ones that failed or were skipped.</p>
      <ErrorNote message={esc.error ?? logs.error ?? calls.error} />
      <div className="mb-3 flex gap-1">
        {tabs.map(([k, label]) => (
          <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1 text-sm ${tab === k ? "bg-brand text-white" : "border border-line bg-card text-muted hover:text-ink"}`}>{label}</button>
        ))}
      </div>
      <Card>
        {tab === "esc" && (
          <Table rows={esc.data} empty="No escalations. Anything the agent cannot or should not handle lands here." cols={[
            { head: "Raised", cell: (e) => fmt.when(e.created_at) },
            { head: "Patient", cell: (e) => <>{e.patient_name || "Patient"}<span className="block text-xs text-muted">{e.patient_phone}</span></> },
            { head: "Reason", cell: (e) => <Badge value={e.reason} tone="alert" /> },
            { head: "Summary", cell: (e) => <span className="text-muted">{e.summary || "–"}</span>, className: "max-w-sm" },
            { head: "Status", cell: (e) => <Badge value={e.status} /> },
            { head: "", cell: (e) => e.status === "OPEN" && <Button tone="primary" onClick={async () => { await api.act("escalations", e.id, "resolve"); esc.refresh(); }}>Resolve</Button> },
          ]} />
        )}
        {tab === "auto" && (
          <Table rows={logs.data} empty="No automations have run yet." cols={[
            { head: "Time", cell: (l) => fmt.time(l.created_at) },
            { head: "Automation", cell: (l) => l.kind.replace(/_/g, " ").toLowerCase() },
            { head: "Patient", cell: (l) => l.patient_name || "–" },
            { head: "Result", cell: (l) => <Badge value={l.result} /> },
            { head: "Detail", cell: (l) => <span className="text-xs text-muted">{String(l.detail.error ?? l.detail.reason ?? l.detail.template ?? l.detail.stage ?? "")}</span>, className: "max-w-xs" },
          ]} />
        )}
        {tab === "calls" && (
          <Table rows={calls.data} empty="The Kipps agent has not called the backend yet." cols={[
            { head: "Time", cell: (c) => fmt.time(c.created_at) },
            { head: "Function", cell: (c) => <code className="text-xs">{c.endpoint}</code> },
            { head: "Patient", cell: (c) => c.patient_name || "–" },
            { head: "Outcome", cell: (c) => <Badge value={c.success ? "SUCCESS" : "FAILED"} /> },
            { head: "Backend said", cell: (c) => <span className="text-xs text-muted">{c.response.code}: {c.response.message}</span> },
          ]} />
        )}
      </Card>
    </div>
  );
}
