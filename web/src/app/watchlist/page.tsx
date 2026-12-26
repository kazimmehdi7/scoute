"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Empty, ErrorNote, Locked } from "@/components/Empty";
import { Safety, Stamp } from "@/components/Stamp";
import { ConfirmButton, Loading, Sparkline, useDelayed } from "@/components/ui";
import { api, errorText, withWs } from "@/lib/api";
import { ago, money } from "@/lib/format";
import type { Alert, WatchItem } from "@/lib/types";

const ALERT_COLORS: Record<string, string> = {
  destroyed: "border-stop bg-stop-tint", weakened: "border-hold bg-hold-tint",
  improved: "border-go bg-go-tint", tariff: "border-customs bg-customs-tint",
};

const RECENT = 6;

export default function WatchlistPage() {
  const { user, workspace } = useAuth();
  const [items, setItems] = useState<WatchItem[] | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const later = useDelayed();

  const load = useCallback(async () => {
    if (!workspace) return;
    try {
      const [watching, all] = await Promise.all([
        api<WatchItem[]>(withWs("/watchlist", workspace.id)), api<Alert[]>(withWs("/alerts", workspace.id)),
      ]);
      setItems(watching);
      setAlerts(all);
      setErr(null);
      if (all.some((a) => !a.read)) {
        await api(withWs("/alerts/read", workspace.id), { method: "POST" });
        window.dispatchEvent(new Event("scoute:alerts-read"));
      }
    } catch (e) { setErr(errorText(e)); }
  }, [workspace]);

  useEffect(() => { load(); }, [load]);

  async function remove(id: string) {
    try {
      await api(`/watchlist/${id}`, { method: "DELETE" });
      await load();
    } catch (e) { setErr(errorText(e)); }
  }

  async function checkNow() {
    if (!workspace) return;
    setChecking(true);
    try {
      await api(withWs("/watchlist/refresh", workspace.id), { method: "POST" });
      later(() => { load(); setChecking(false); }, 2500);
    } catch (e) {
      setErr(errorText(e));
      setChecking(false);
    }
  }

  if (user && !user.limits.watch_items) {
    return <AppShell title="Watchlist"><Locked what="The watchlist, with daily price checks and alerts," /></AppShell>;
  }

  return (
    <AppShell
      title="Watchlist"
      actions={items?.length ? (
        <button className="btn-quiet text-xs" disabled={checking} onClick={checkNow}>{checking ? "Checking…" : "Check prices now"}</button>
      ) : null}
    >
      <ErrorNote message={err} />
      {!items ? !err && <Loading /> : (
        <div className="grid gap-6 xl:grid-cols-[1.7fr_1fr] [&>section]:min-w-0">
          <section>
            <p className="mb-3 text-sm text-muted">
              Checked every day. {items.length} of {user?.limits.watch_items} places used.{" "}
              {!user?.settings.alert_email ? "Email alerts are off." : user.email_verified ? "Alerts are emailed to you."
                : <>Verify your email in <Link href="/settings">Settings</Link> to get alerts by email.</>}
            </p>
            {items.length === 0 ? (
              <Empty title="You aren't watching any products" body="Open a product and choose “Watch prices”. We recalculate its profit every day and tell you when it changes."
                     href="/feed" cta="See today's products" />
            ) : (
              <div className="panel divide-y divide-rule">
                {items.map((w) => (
                  <div key={w.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                    <div className="min-w-[180px] flex-1 basis-44">
                      <Link href={`/opportunity/${w.opportunity_id}`} className="font-semibold text-ink">{w.title}</Link>
                      <p className="mt-1 text-xs text-muted">
                        Sells for {money(w.last.sell)}, supplier {money(w.last.supplier)}, pay at most {money(w.last.max_buy_price)}. Checked {ago(w.last_checked)}.
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                      <Sparkline points={w.history} />
                      <div className="w-20 text-right">
                        <p className={`num font-extrabold ${w.last.net > 0 ? "text-go" : "text-stop"}`}>{money(w.last.net)}</p>
                        <Safety level={w.last.safety} />
                      </div>
                      <Stamp action={w.last.action} />
                      <ConfirmButton onConfirm={() => remove(w.id)}>Remove</ConfirmButton>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 font-bold">Alerts</h2>
            {alerts.length === 0 ? (
              <p className="panel p-5 text-sm leading-relaxed text-muted">
                Nothing yet. You get an alert when profit per sale drops or rises by 25% or more, when it turns negative,
                or when the import duty changes.
              </p>
            ) : (
              <ul className="space-y-2.5">
                {(showAll ? alerts : alerts.slice(0, RECENT)).map((a) => (
                  <li key={a.id} className={`rounded border-l-4 p-4 text-sm ${ALERT_COLORS[a.kind] ?? "border-rule bg-surface"}`}>
                    <div className="flex items-start justify-between gap-3">
                      <p className="font-semibold">{!a.read && <span className="mr-1.5 text-stop">New</span>}{a.title}</p>
                      <span className="shrink-0 text-xs text-muted">{ago(a.created_at)}</span>
                    </div>
                    <p className="mt-1 leading-relaxed">{a.body}</p>
                  </li>
                ))}
                {alerts.length > RECENT && !showAll && (
                  <li><button className="text-sm font-semibold text-customs underline" onClick={() => setShowAll(true)}>Show all {alerts.length} alerts</button></li>
                )}
              </ul>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
}
