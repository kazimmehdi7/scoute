"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Empty, ErrorNote } from "@/components/Empty";
import { OpportunityTable } from "@/components/OpportunityTable";
import { api, errorText, withWs } from "@/lib/api";
import { Kpi, Loading } from "@/components/ui";
import { money } from "@/lib/format";
import type { Brief, Card } from "@/lib/types";

type Feed = {
  items: Card[];
  date: string | null;
  brief: Brief;
  total: number;
  free_limit: number;
  building: boolean;
};

export default function FeedPage() {
  const { user, workspace } = useAuth();
  const [feed, setFeed] = useState<Feed | null>(null);
  const [filter, setFilter] = useState<"all" | "source" | "wait" | "safe">("all");
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!workspace) return;
    api<Feed>(withWs("/feed", workspace.id))
      .then((f) => {
        setFeed(f);
        setErr(null);
      })
      .catch((e) => setErr(errorText(e)));
  }, [workspace]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!feed?.building) return;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [feed, load]);

  const all = feed?.items ?? [];
  const filters = {
    all: { label: "All", items: all },
    source: { label: "Worth sourcing", items: all.filter((i) => i.action.startsWith("SOURCE")) },
    wait: { label: "Rising, not ready", items: all.filter((i) => i.action === "WAIT") },
    safe: { label: "Safest", items: all.filter((i) => i.safety === "HIGH") },
  };
  const { items } = filters[filter];
  const sourceable = filters.source.items;
  const averageProfit = sourceable.reduce((sum, i) => sum + (i.net ?? 0), 0) / (sourceable.length || 1);

  return (
    <AppShell
      title="Daily opportunities"
      actions={
        <div className="flex items-center gap-2">
          <Link href="/search" className="btn-quiet hidden text-xs font-medium sm:inline-flex">
            Check a product
          </Link>
          <Link href="/onboarding" className="btn-quiet text-xs font-medium">
            Edit preferences
          </Link>
        </div>
      }
    >
      <ErrorNote message={err} />

      {feed && workspace && !workspace.has_brief && (
        <div className="mb-5 flex items-center justify-between gap-4 rounded-md border border-customs/30 bg-paper/60 px-4 py-3 text-sm text-ink">
          <span>
            This list uses default preferences. Set your categories, price range and sales channel to make it yours.
          </span>
          <Link href="/onboarding" className="shrink-0 font-semibold text-customs hover:underline">
            Set preferences
          </Link>
        </div>
      )}

      {!feed ? (
        !err && <Loading>Loading today&apos;s products…</Loading>
      ) : !feed.date ? (
        <Empty
          title={feed.building ? "Building today's list" : "No list yet"}
          body={feed.building ? "Finding rising products, matching suppliers and counting every cost. This page updates by itself." : "The list is built once a day. You can check any product yourself in the meantime."}
          href="/search"
          cta="Check a product"
        />
      ) : (
        <>
          <div className="stagger mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi label="Products today" value={feed.total} accent="customs"
                 note={new Date(`${feed.date}T00:00`).toLocaleDateString("en-US", { month: "long", day: "numeric" })} />
            <Kpi label="Worth sourcing" value={sourceable.length} accent="success" tone="text-go" note="Clear your profit target" />
            <Kpi label="Average profit" value={sourceable.length ? money(averageProfit) : "—"} note="Per sale, worth sourcing" />
            <Kpi label="Safest" value={filters.safe.items.length} accent="hold" note="25%+ room before a loss" />
          </div>

          <div className="mb-4 flex flex-wrap gap-1.5" role="group" aria-label="Filter products">
            {Object.entries(filters).map(([key, { label, items }]) => (
              <button key={key} aria-pressed={filter === key} onClick={() => setFilter(key as typeof filter)}
                      className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${filter === key
                        ? "border-transparent bg-grad-customs text-white" : "border-rule bg-surface text-muted hover:border-rule-strong hover:text-ink"}`}>
                {label} ({items.length})
              </button>
            ))}
          </div>
          {items.length ? (
            <OpportunityTable items={items} />
          ) : (
            <Empty
              title={all.length ? "Nothing in this filter" : "No products match your preferences today"}
              body="Try a wider price range, more categories or a lower minimum profit."
              href="/onboarding"
              cta="Edit preferences"
            />
          )}
          {user?.plan === "free" && feed.total > feed.free_limit && (
            <div className="mt-5 rounded border border-rule bg-paper/50 p-4 text-sm text-muted flex items-center justify-between">
              <span>
                The free plan shows the full cost breakdown for the top {feed.free_limit} products.
              </span>
              <Link href="/pricing" className="font-semibold text-customs hover:underline">
                See Pro
              </Link>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
