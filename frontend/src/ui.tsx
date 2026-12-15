import { ReactNode } from "react";

const TONES: Record<string, string> = {
  brand: "bg-brand-soft text-brand",
  amber: "bg-amber-soft text-amber",
  alert: "bg-alert-soft text-alert",
  blue: "bg-blue-soft text-blue",
  grey: "bg-[#eceeea] text-muted",
};

const STATUS_TONE: Record<string, string> = {
  BOOKED: "brand", COMPLETED: "blue", CANCELLED: "grey", NO_SHOW: "alert",
  WAITING: "amber", OFFERED: "amber", ACCEPTED: "brand", DECLINED: "grey", EXPIRED: "grey", LOST: "alert",
  OPEN: "alert", RESOLVED: "brand", SUCCESS: "brand", FAILED: "alert", SKIPPED: "grey",
  "New Lead": "grey", Qualified: "blue", "Appointment Booked": "brand", Waitlisted: "amber",
  "Appointment Completed": "blue", "Follow-up Required": "alert",
};

export function Badge({ value, tone }: { value: string; tone?: string }) {
  const t = TONES[tone ?? STATUS_TONE[value] ?? "grey"];
  return <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${t}`}>{value.replace("_", " ")}</span>;
}

export function Card({ title, aside, children, className = "" }: { title?: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-line bg-card ${className}`}>
      {title && (
        <header className="flex items-center justify-between border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold">{title}</h2>
          {aside}
        </header>
      )}
      {children}
    </section>
  );
}

export function Table<T>({ rows, cols, empty = "Nothing here yet." }: {
  rows: T[] | null;
  cols: { head: string; cell: (r: T) => ReactNode; className?: string }[];
  empty?: string;
}) {
  if (!rows) return <p className="p-4 text-sm text-muted">Loading…</p>;
  if (!rows.length) return <p className="p-4 text-sm text-muted">{empty}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line text-xs text-muted">
            {cols.map((c) => <th key={c.head} className={`px-4 py-2 font-medium ${c.className ?? ""}`}>{c.head}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line last:border-0 hover:bg-paper/60">
              {cols.map((c) => <td key={c.head} className={`px-4 py-2.5 align-top ${c.className ?? ""}`}>{c.cell(r)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const fmt = {
  when: (iso: string) => new Date(iso).toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }),
  time: (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", second: "2-digit" }),
  date: (d: string) => new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
};

export function Button({ children, onClick, tone = "default" }: { children: ReactNode; onClick: () => void; tone?: "default" | "danger" | "primary" }) {
  const cls = tone === "primary" ? "bg-brand text-white hover:bg-[#0b6553]" : tone === "danger" ? "text-alert hover:bg-alert-soft border border-line" : "border border-line hover:bg-paper";
  return <button onClick={onClick} className={`rounded px-2.5 py-1 text-xs font-medium ${cls}`}>{children}</button>;
}

export function ErrorNote({ message }: { message: string | null }) {
  return message ? <p role="alert" className="mb-3 rounded border border-alert/30 bg-alert-soft px-3 py-2 text-sm text-alert">{message}</p> : null;
}
