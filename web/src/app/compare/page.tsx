"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Empty, ErrorNote } from "@/components/Empty";
import { Safety, Stamp } from "@/components/Stamp";
import { Loading } from "@/components/ui";
import { api, errorText, withWs } from "@/lib/api";
import { money, pct } from "@/lib/format";
import type { Opportunity } from "@/lib/types";

type Row = { label: string; value: (o: Opportunity) => number | null | undefined; format: (n: number) => string; best?: "high" | "low" };

const breakPrice = (o: Opportunity) => o.failure?.points.find((p) => p.key === "sell")?.distance;
const ROWS: Row[] = [
  { label: "You keep per sale", value: (o) => o.profit?.net, format: (n) => money(n), best: "high" },
  { label: "Share of the price", value: (o) => o.profit?.margin, format: (n) => pct(n), best: "high" },
  { label: "Selling price", value: (o) => o.profit?.sell, format: (n) => money(n) },
  { label: "Product, shipping and duty", value: (o) => o.profit?.landed, format: (n) => money(n), best: "low" },
  { label: "Pay the supplier at most", value: (o) => o.profit?.max_buy_price, format: (n) => money(n) },
  { label: "Pay for ads at most, per sale", value: (o) => o.profit?.max_ad_per_sale, format: (n) => money(n), best: "high" },
  { label: "Price can fall before a loss", value: breakPrice, format: (n) => pct(n), best: "high" },
  { label: "Sales to earn back your budget", value: (o) => o.breakeven?.units, format: (n) => n.toLocaleString(), best: "low" },
  { label: "Supplier match", value: (o) => o.match_confidence, format: (n) => pct(n), best: "high" },
];

export default function ComparePage() {
  return <AppShell title="Compare products"><Suspense fallback={<Loading />}><Comparison /></Suspense></AppShell>;
}

function Comparison() {
  const ids = useSearchParams().get("ids") ?? "";
  const { workspace } = useAuth();
  const [products, setProducts] = useState<Opportunity[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!workspace) return;
    let current = true;
    const wanted = [...new Set(ids.split(",").filter(Boolean))].slice(0, 3);
    Promise.all(wanted.map((id) => api<Opportunity>(withWs(`/opportunities/${encodeURIComponent(id)}`, workspace.id))))
      .then((found) => { if (current) { setProducts(found); setErr(null); } })
      .catch((e) => { if (current) setErr(errorText(e)); });
    return () => { current = false; };
  }, [ids, workspace]);

  if (err) return <ErrorNote message={err} />;
  if (!products) return <Loading />;
  if (products.length < 2) {
    return <Empty title="Pick two or three products" body="Tick the boxes in your daily list, then choose Compare." href="/feed" cta="Go to the daily list" />;
  }

  return (
    <div className="panel relative overflow-x-auto">
      <table className="w-full min-w-[640px] table-fixed text-sm">
        <thead>
          <tr className="border-b-2 border-ink align-top">
            <th className="w-[26%] p-5 text-left font-normal text-muted">The best value in each row is highlighted.</th>
            {products.map((o) => (
              <th key={o.id} className="space-y-3 p-5 text-left font-normal">
                <Link href={`/opportunity/${o.id}`} className="block text-base font-bold leading-snug text-ink">{o.sell.title}</Link>
                <Stamp action={o.action} />
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {ROWS.map((row) => {
            const values = products.map(row.value);
            const known = values.filter((v): v is number => typeof v === "number");
            const best = row.best && new Set(known).size > 1 ? Math[row.best === "high" ? "max" : "min"](...known) : null;
            return (
              <tr key={row.label}>
                <th className="px-5 py-3 text-left font-medium text-muted">{row.label}</th>
                {values.map((v, i) => (
                  <td key={products[i].id} className="num px-5 py-3 text-base">
                    {typeof v !== "number" ? (products[i].locked ? "Pro plan" : "—")
                      : v === best ? <mark className="bg-canary px-1.5 py-0.5 font-bold text-ink">{row.format(v)}<span className="sr-only"> (best)</span></mark> : row.format(v)}
                  </td>
                ))}
              </tr>
            );
          })}
          <tr><th className="px-5 py-3 text-left font-medium text-muted">Safety</th>
            {products.map((o) => <td key={o.id} className="px-5 py-3"><Safety level={o.failure?.safety} /></td>)}</tr>
          <tr className="align-top"><th className="px-5 py-3 text-left font-medium text-muted">Why</th>
            {products.map((o) => <td key={o.id} className="px-5 py-3 leading-relaxed">{o.verdict.reasons.join(". ")}</td>)}</tr>
        </tbody>
      </table>
    </div>
  );
}
