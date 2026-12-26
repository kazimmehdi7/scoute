"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Empty, ErrorNote, Locked } from "@/components/Empty";
import { ConfirmButton, Kpi, Loading, Sparkline, useDelayed } from "@/components/ui";
import { api, errorText, withWs } from "@/lib/api";
import { ago, money, pct } from "@/lib/format";
import type { SentinelData, SentinelItem } from "@/lib/types";

const LEVELS = {
  CRITICAL: { label: "Losing money", badge: "bg-stop", border: "border-stop/60" },
  WARNING: { label: "At risk", badge: "bg-hold", border: "border-hold/60" },
  STABLE: { label: "On target", badge: "bg-customs", border: "border-rule" },
  THRIVING: { label: "Room to scale", badge: "bg-go", border: "border-rule" },
};

export default function SentinelPage() {
  const { user, workspace } = useAuth();
  const [data, setData] = useState<SentinelData | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const later = useDelayed();

  const load = useCallback(() => {
    if (!workspace) return;
    api<SentinelData>(withWs("/sentinel", workspace.id))
      .then((d) => { setData(d); setErr(null); })
      .catch((e) => setErr(errorText(e)));
  }, [workspace]);

  useEffect(load, [load]);

  async function refresh() {
    if (!workspace) return;
    setChecking(true);
    try {
      await api(withWs("/sentinel/refresh", workspace.id), { method: "POST" });
      later(() => { load(); setChecking(false); }, 2500);
    } catch (e) {
      setErr(errorText(e));
      setChecking(false);
    }
  }

  async function remove(id: string) {
    try {
      await api(`/sentinel/${id}`, { method: "DELETE" });
      load();
    } catch (e) { setErr(errorText(e)); }
  }

  if (user && !user.limits.sentinel_items) {
    return <AppShell title="Margin Sentinel"><Locked what="Margin Sentinel" /></AppShell>;
  }

  return (
    <AppShell
      title="Margin Sentinel"
      actions={data?.items.length ? (
        <button className="btn-quiet text-xs" disabled={checking} onClick={refresh}>{checking ? "Checking…" : "Check prices now"}</button>
      ) : null}
    >
      <ErrorNote message={err} />
      <p className="mb-6 max-w-3xl text-sm leading-relaxed text-muted">
        For products you already advertise. Enter what you really pay in ads per sale, and Sentinel compares it with the most
        the product can afford at today&apos;s prices, duty and fees. It checks every day and alerts you when a product gets worse.
      </p>

      {!data ? !err && <Loading /> : data.items.length === 0 ? (
        <Empty title="No products here yet" body="Open a product you sell or plan to sell and choose “Track ad costs”."
               href="/feed" cta="See today's products" />
      ) : (
        <div className="space-y-6">
          <div className="stagger grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi label="Products tracked" value={data.kpis.monitored} accent="customs" />
            <Kpi label="Losing money" value={data.kpis.critical} accent={data.kpis.critical ? "accent-warm" : "success"}
                 tone={data.kpis.critical ? "text-stop" : "text-go"} />
            <Kpi label="At risk" value={data.kpis.warning} accent="hold" />
            <Kpi label="Using your real ad cost" value={`${data.kpis.using_real_cpa} of ${data.kpis.monitored}`} />
          </div>
          {data.items.map((item) => (
            <SentinelCard key={item.id} item={item} onSaved={load} onError={setErr} onRemove={() => remove(item.id)} />
          ))}
        </div>
      )}
    </AppShell>
  );
}

function SentinelCard({ item, onSaved, onError, onRemove }: {
  item: SentinelItem; onSaved: () => void; onError: (message: string) => void; onRemove: () => void;
}) {
  const h = item.health;
  const level = LEVELS[h.threat_level];
  return (
    <article className={`panel overflow-hidden border ${level.border}`}>
      <header className="flex flex-wrap items-center gap-3 border-b border-rule bg-surface-sunken px-5 py-3">
        <span className={`rounded px-2.5 py-0.5 text-xs font-bold text-white ${level.badge}`}>{level.label}</span>
        <Link href={`/opportunity/${item.opportunity_id}`} className="min-w-0 flex-1 truncate font-semibold text-ink">{item.title}</Link>
        <span className="text-xs text-muted">Checked {ago(item.last_scanned_at)}</span>
      </header>

      <div className="grid gap-6 p-5 md:grid-cols-[1.3fr_1fr]">
        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Figure label="You keep per sale" value={money(h.net_profit)} note={`${pct(h.margin)} of ${money(item.sell)}`} tone={h.net_profit > 0 ? "text-go" : "text-stop"} />
            <Figure label="Most you can pay for ads" value={money(Math.max(0, h.max_cpa))} note="per sale, on target" />
            <Figure label={h.cpa_reported ? "You pay for ads" : "Planned ad cost"} value={money(h.cpa)} note="per sale" />
            <Figure label="Room left" value={money(h.headroom, true)} note="per sale" tone={h.headroom >= 0 ? "text-go" : "text-stop"} />
          </dl>
          <CpaForm item={item} onSaved={onSaved} onError={onError} />
        </div>

        <div className="flex flex-col justify-between gap-4 border-t border-rule pt-4 md:border-l md:border-t-0 md:pl-6 md:pt-0">
          <div className="text-sm">
            {h.reasons.map((r) => <p key={r} className="font-semibold">{r}</p>)}
            <ul className="mt-2 list-disc space-y-1.5 pl-4 text-muted">
              {h.recommendations.map((r) => <li key={r}>{r}</li>)}
            </ul>
          </div>
          <div className="flex items-end justify-between">
            <ConfirmButton onConfirm={onRemove}>Stop tracking</ConfirmButton>
            <Sparkline points={item.history} />
          </div>
        </div>
      </div>
    </article>
  );
}

function Figure({ label, value, note, tone = "text-ink" }: { label: string; value: string; note: string; tone?: string }) {
  return (
    <div className="rounded border border-rule bg-surface-sunken p-3">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`num mt-0.5 text-lg font-bold ${tone}`}>{value}</dd>
      <dd className="text-xs text-muted">{note}</dd>
    </div>
  );
}

function CpaForm({ item, onSaved, onError }: { item: SentinelItem; onSaved: () => void; onError: (message: string) => void }) {
  const [value, setValue] = useState(item.reported_cpa?.toString() ?? "");
  const [saving, setSaving] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await api(`/sentinel/${item.id}`, { method: "PATCH", body: { reported_cpa: value === "" ? null : Number(value) } });
      onSaved();
    } catch (e) { onError(errorText(e)); } finally { setSaving(false); }
  }

  const id = `cpa-${item.id}`;
  return (
    <form onSubmit={save} className="flex flex-wrap items-end gap-3">
      <div>
        <label htmlFor={id} className="label">Your real ad cost per sale ($)</label>
        <input id={id} className="field num w-32" type="number" min="0" step="0.01" placeholder={item.health.cpa.toFixed(2)}
               value={value} onChange={(e) => setValue(e.target.value)} />
      </div>
      <button className="btn-quiet" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
      <p className="basis-full text-xs text-muted">In your ad account this is cost per purchase (CPA). Clear the field to go back to your planned budget.</p>
    </form>
  );
}
