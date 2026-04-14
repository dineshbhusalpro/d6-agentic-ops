/**
 * OnboardForm.tsx — Client selector + onboarding start form.
 * Fetches available clients from /api/clients and shows a dropdown.
 * Falls back to free-text input if the fetch fails.
 */
import { useState, useEffect } from "react";

interface OnboardFormProps {
  onStarted: (runId: string, clientName: string) => void;
  disabled?: boolean;
}

/** Dropdown + submit form for starting a new client onboarding run. */
export function OnboardForm({ onStarted, disabled }: OnboardFormProps) {
  const [clients, setClients] = useState<string[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/clients")
      .then((r) => r.json())
      .then((data: { clients: string[] }) => setClients(data.clients))
      .catch(() => {/* silently fall back to empty list */});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const name = selected.trim();
    if (!name) return;

    setLoading(true);
    setError(null);

    try {
      const res = await fetch("/api/onboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_name: name }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error((body as { error?: string }).error ?? `HTTP ${res.status}`);
      }

      const data = await res.json() as { run_id: string; status: string };
      setSelected("");
      onStarted(data.run_id, name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start run");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-2">
      {clients.length > 0 ? (
        <select
          className="bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm w-full focus:outline-none focus:border-blue-500 disabled:opacity-50"
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
          disabled={disabled || loading}
        >
          <option value="">Select a client…</option>
          {clients.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      ) : (
        <input
          className="bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm w-full focus:outline-none focus:border-blue-500 disabled:opacity-50"
          placeholder="Client name"
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
          disabled={disabled || loading}
        />
      )}
      <button
        type="submit"
        className="bg-blue-600 hover:bg-blue-500 text-white rounded px-3 py-2 text-sm font-medium disabled:opacity-50 transition-colors"
        disabled={disabled || loading || !selected.trim()}
      >
        {loading ? "Starting…" : "Start Onboarding"}
      </button>
      {error && (
        <p className="text-xs text-red-400">{error}</p>
      )}
    </form>
  );
}
