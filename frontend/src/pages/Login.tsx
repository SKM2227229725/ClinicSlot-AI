import { FormEvent, useState } from "react";
import { api } from "../api";
import { ErrorNote } from "../ui";

export default function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      onLogin((await api.login(username, password)).token);
    } catch {
      setError("Wrong username or password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen place-items-center px-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-lg border border-line bg-card p-6">
        <h1 className="text-xl font-bold tracking-tight">ClinicSlot AI</h1>
        <p className="mb-5 mt-1 text-sm text-muted">Sign in to the reception console.</p>
        <ErrorNote message={error} />
        <label className="mb-3 block text-sm font-medium">Username
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus required className="mt-1 w-full rounded border border-line px-3 py-2" />
        </label>
        <label className="mb-5 block text-sm font-medium">Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required className="mt-1 w-full rounded border border-line px-3 py-2" />
        </label>
        <button disabled={busy} className="w-full rounded bg-brand py-2 text-sm font-semibold text-white hover:bg-[#0b6553] disabled:opacity-60">{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </div>
  );
}
