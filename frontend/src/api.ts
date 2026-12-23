const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://127.0.0.1:8000/api";
const TOKEN_KEY = "clinicslot_token";

export const auth = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = auth.get();
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Token ${token}` } : {}), ...init.headers },
  });
  if (res.status === 401 || res.status === 403) {
    auth.clear();
    window.dispatchEvent(new Event("clinicslot-logout"));
    throw new ApiError("Please sign in again.", res.status);
  }
  const body = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError((body && (body.detail || body.non_field_errors?.[0])) || `Request failed (${res.status})`, res.status);
  return body as T;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ token: string }>("/auth/login/", { method: "POST", body: JSON.stringify({ username, password }) }),
  stats: () => request<Stats>("/stats/"),
  list: <T,>(resource: string, query = "") => request<{ results: T[] }>(`/${resource}/?${query}`).then((r) => r.results),
  act: <T,>(resource: string, id: number, action: string) => request<T>(`/${resource}/${id}/${action}/`, { method: "POST" }),
  doctorSlots: (doctorId: number, date: string) =>
    request<{ slots: SlotOption[] }>(`/doctors/${doctorId}/slots/?date=${encodeURIComponent(date)}`).then((r) => r.slots),
  bookAppointment: (payload: { patient_name: string; patient_phone: string; doctor_id: number; slot_start: string }) =>
    request<Appointment>("/appointments/", { method: "POST", body: JSON.stringify(payload) }),
  createDoctor: (payload: { name: string; speciality: string; slot_minutes: number }) =>
    request<Doctor>("/doctors/", { method: "POST", body: JSON.stringify(payload) }),
};

export interface SlotOption { start: string; label: string; }

export interface Stats {
  upcoming: number; today: number; cancelled_7d: number; slots_recovered_7d: number; recovery_rate_7d: number;
  waiting: number; live_offers: number; open_escalations: number; no_shows_7d: number; stages: Record<string, number>;
}
export interface Appointment {
  id: number; patient_name: string; patient_phone: string; doctor_name: string; start_at: string; status: string;
  confirmed_at: string | null; reminder_sent_at: string | null; source: string;
}
export interface Patient {
  id: number; name: string; phone: string; language: string; stage: string; kipps_contact_id: string;
  last_crm_sync_at: string | null; appointments_count: number;
}
export interface Doctor { id: number; name: string; speciality: string; clinic_name: string; slot_minutes: number; hours: string[]; }
export interface WaitlistRow {
  id: number; patient_name: string; patient_phone: string; doctor_name: string; date_from: string; date_to: string;
  part_of_day: string; status: string; created_at: string;
}
export interface Offer { id: number; patient_name: string; doctor_name: string; start_at: string; status: string; offered_at: string; expires_at: string; }
export interface Escalation { id: number; patient_name: string; patient_phone: string; reason: string; summary: string; status: string; created_at: string; }
export interface LogRow { id: number; kind: string; result: string; patient_name: string; detail: Record<string, unknown>; created_at: string; }
export interface Call { id: number; endpoint: string; patient_name: string; request: Record<string, unknown>; response: { success?: boolean; code?: string; message?: string }; success: boolean; created_at: string; }
