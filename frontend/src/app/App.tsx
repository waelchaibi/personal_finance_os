import { useEffect, useState } from "react";

import { apiBaseUrl, getHealth, getReadiness } from "../lib/api";

type LoadState =
  | { kind: "loading" }
  | { kind: "ok"; health: string; ready: string; database: string }
  | { kind: "error"; message: string };

export default function App() {
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [health, ready] = await Promise.all([getHealth(), getReadiness()]);
        if (!cancelled) {
          setState({
            kind: "ok",
            health: health.status,
            ready: ready.status,
            database: ready.database,
          });
        }
      } catch (error) {
        if (!cancelled) {
          const message = error instanceof Error ? error.message : "Backend request failed";
          setState({ kind: "error", message });
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center px-6 py-12">
      <p className="text-sm uppercase tracking-[0.2em] text-stone-500">Phase 0 foundation</p>
      <h1 className="mt-2 text-3xl font-semibold">Personal Finance OS</h1>
      <p className="mt-3 text-stone-600">
        The shell calls the backend at <code>{apiBaseUrl}</code>.
      </p>
      <section className="mt-8 rounded-xl border border-stone-300 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-medium">Backend health</h2>
        {state.kind === "loading" && <p className="mt-3 text-stone-600">Checking backend…</p>}
        {state.kind === "ok" && (
          <dl className="mt-4 grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
            <dt className="text-stone-500">Liveness</dt>
            <dd data-testid="health-status">{state.health}</dd>
            <dt className="text-stone-500">Readiness</dt>
            <dd data-testid="ready-status">{state.ready}</dd>
            <dt className="text-stone-500">Database</dt>
            <dd data-testid="database-status">{state.database}</dd>
          </dl>
        )}
        {state.kind === "error" && (
          <p className="mt-3 text-red-700" data-testid="health-error">
            Backend unavailable: {state.message}
          </p>
        )}
      </section>
    </main>
  );
}
