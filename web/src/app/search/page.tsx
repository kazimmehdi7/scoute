"use client";

import { useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Empty, ErrorNote } from "@/components/Empty";
import { OpportunityTable } from "@/components/OpportunityTable";
import { api, errorText } from "@/lib/api";
import type { Card } from "@/lib/types";

type Job = { status: "queued" | "running" | "done" | "failed"; progress: string; error: string; items: Card[]; query: string };

const PRESETS = [
  "Silicone baking mat", "Dog harness", "Yoga mat", "Camping lantern", "Resistance bands",
];

export default function SearchPage() {
  const { workspace } = useAuth();
  const [q, setQ] = useState("");
  const [mode, setMode] = useState("dropship");
  const [job, setJob] = useState<Job | null>(null);
  const [left, setLeft] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (workspace?.brief?.mode) setMode(workspace.brief.mode);
  }, [workspace]);

  useEffect(() => {
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, []);

  async function executeSearch(queryToRun: string, searchMode = mode) {
    if (queryToRun.trim().length < 2) return;
    setErr(null);
    setJob({
      status: "queued",
      progress: "Starting",
      error: "",
      items: [],
      query: queryToRun,
    });

    try {
      const r = await api<{ job_id: string; remaining_today: number }>("/search", {
        method: "POST",
        body: { query: queryToRun, mode: searchMode },
      });
      setLeft(r.remaining_today);
      if (timer.current) clearInterval(timer.current);
      timer.current = setInterval(async () => {
        try {
          const s = await api<Job>(`/search/${r.job_id}`);
          setJob(s);
          if (s.status === "done" || s.status === "failed") {
            clearInterval(timer.current!);
            timer.current = null;
          }
        } catch (e) {
          setErr(errorText(e));
          clearInterval(timer.current!);
        }
      }, 1500);
    } catch (e) {
      setErr(errorText(e));
      setJob(null);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    executeSearch(q);
  }

  const busy = job && (job.status === "queued" || job.status === "running");

  return (
    <AppShell title="Check a product">
      <div className="kpi-card p-5 shadow-sm" style={{ "--tile-accent": "var(--customs)" } as React.CSSProperties}>
        <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
          <label className="sr-only" htmlFor="q">
            Product
          </label>
          <input
            id="q"
            className="field flex-1 text-sm"
            placeholder="What product? For example: dog harness"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select
            className="field sm:w-44 text-xs font-medium"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            aria-label="How you sell"
          >
            <option value="dropship">Dropship</option>
            <option value="resell">Resell</option>
            <option value="affiliate">Affiliate</option>
          </select>
          <button className="btn-primary text-xs font-semibold px-5" disabled={!!busy}>
            {busy ? "Checking…" : "Check profit"}
          </button>
        </form>
        <div className="mt-3.5 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-muted font-medium">Try:</span>
          {PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              disabled={!!busy}
              onClick={() => {
                setQ(preset);
                executeSearch(preset);
              }}
              className="rounded-full border border-rule bg-surface-sunken px-2.5 py-1 text-ink/80 transition-all duration-150 hover:border-customs hover:bg-customs-tint hover:text-customs"
            >
              {preset}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-2.5 flex items-center justify-between text-xs text-muted">
        <span>
          Finds matching listings and suppliers, then counts duty, fees, ads and returns.
        </span>
        {left !== null && (
          <span className="font-semibold text-ink">
            {left} {left === 1 ? "check" : "checks"} left today
          </span>
        )}
      </div>
      <div className="mt-6">
        <ErrorNote
          message={
            err ||
            (job?.status === "failed" ? job.error : null)
          }
        />

        {busy && (
          <div className="kpi-card p-10 text-center shadow-sm">
            <div className="mx-auto mb-3 h-6 w-6 animate-spin rounded-full border-2 border-rule border-t-customs" />
            <p className="text-sm font-bold text-ink">{job?.progress}…</p>
            <p className="mt-1 text-xs text-muted">
              Live checks can take a minute.
            </p>
          </div>
        )}

        {job?.status === "done" &&
          (job.items.length ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs text-muted">
                <span>
                  Results for <strong className="text-ink">{job.query}</strong>
                </span>
              </div>
              <OpportunityTable items={job.items} />
            </div>
          ) : (
            <Empty
              title="Nothing found"
              body="Try a shorter, simpler name: “baking mat” instead of a full listing title."
            />
          ))}

        {!job && (
          <Empty
            title="Will it make money?"
            body="Type a product to see what you would keep per sale and what would break it."
          />
        )}
      </div>
    </AppShell>
  );
}
