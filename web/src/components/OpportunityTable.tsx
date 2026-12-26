"use client";

import Link from "next/link";
import { useState } from "react";
import { Stamp, Safety } from "./Stamp";
import { downloadCsv } from "@/lib/csv";
import { money, pct } from "@/lib/format";
import type { Card } from "@/lib/types";

type SortKey = "net" | "margin" | "sell" | "supplier";
const SORTS: [SortKey, string][] = [["net", "Profit"], ["margin", "Margin"], ["sell", "Price"], ["supplier", "Supplier"]];
const MAX_COMPARE = 3;

function valueOf(c: Card, key: SortKey): number | null {
  if (key === "net") return c.commission ?? c.net;
  return key === "supplier" ? c.supplier_price : c[key];
}

export function OpportunityTable({ items }: { items: Card[] }) {
  const [sort, setSort] = useState<{ key: SortKey; asc: boolean }>({ key: "net", asc: false });
  const [picked, setPicked] = useState<string[]>([]);

  // Products without the sorted number (no supplier yet) always go last.
  const sorted = [...items].sort((a, b) => {
    const [x, y] = [valueOf(a, sort.key), valueOf(b, sort.key)];
    if (x === null || y === null) return Number(x === null) - Number(y === null);
    return sort.asc ? x - y : y - x;
  });
  const selected = picked.filter((id) => items.some((c) => c.id === id));
  const toggle = (id: string) => setPicked(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);

  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-rule px-4 py-2.5 text-sm">
        <div className="flex items-center gap-1" role="group" aria-label="Sort by">
          <span className="mr-1 text-muted">Sort</span>
          {SORTS.map(([key, label]) => (
            <button key={key} aria-pressed={sort.key === key} onClick={() => setSort({ key, asc: sort.key === key && !sort.asc })}
                    className={`rounded px-2 py-1 font-medium ${sort.key === key ? "bg-ink text-white" : "text-muted hover:text-ink"}`}>
              {label}{sort.key === key && <span aria-label={sort.asc ? "lowest first" : "highest first"}>{sort.asc ? " ↑" : " ↓"}</span>}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-4">
          {selected.length > 1
            ? <Link href={`/compare?ids=${selected.join(",")}`} className="btn-primary py-1.5">Compare {selected.length}</Link>
            : <span className="hidden text-muted sm:inline">Tick two or three to compare</span>}
          <button onClick={() => downloadCsv(sorted, "scoute-products.csv")} className="font-semibold text-customs underline">Download CSV</button>
        </div>
      </div>

      <ul className="divide-y divide-rule md:hidden">
        {sorted.map((c) => (
          <li key={c.id} className="flex gap-3 p-4">
            <Pick card={c} picked={selected} onToggle={toggle} />
            <Link href={`/opportunity/${c.id}`} className="flex min-w-0 flex-1 justify-between gap-3 text-ink">
              <span className="min-w-0">
                <span className="block font-semibold leading-snug">{c.title}</span>
                <span className="mt-1 block text-xs text-muted">Sells for {money(c.sell)}{c.supplier_price !== null && `, supplier ${money(c.supplier_price)}`}</span>
              </span>
              <span className="flex shrink-0 flex-col items-end gap-2"><Profit card={c} /><Stamp action={c.action} /></span>
            </Link>
          </li>
        ))}
      </ul>

      <div className="hidden overflow-x-auto md:block">
        <table className="w-full min-w-[860px] text-sm">
          <thead>
            <tr className="border-b border-rule bg-surface-sunken text-xs text-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-semibold">
              <th><span className="sr-only">Compare</span></th>
              <th className="text-left">Product</th>
              <th className="text-right">Price</th>
              <th className="text-right">Supplier</th>
              <th className="text-right">Duty</th>
              <th className="text-right">Other costs</th>
              <th className="text-right">You keep</th>
              <th className="text-right">Pay supplier at most</th>
              <th className="text-left">Safety</th>
              <th className="text-center">Verdict</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {sorted.map((c) => (
              <tr key={c.id} className={`[&>td]:px-3 [&>td]:py-3 ${selected.includes(c.id) ? "bg-canary-tint" : "hover:bg-surface-sunken"}`}>
                <td className="w-8"><Pick card={c} picked={selected} onToggle={toggle} /></td>
                <td>
                  <div className="flex items-center gap-3">
                    {c.image_url && <img src={c.image_url} alt="" className="h-10 w-10 shrink-0 rounded border border-rule object-contain" loading="lazy" />}
                    <div>
                      <Link href={`/opportunity/${c.id}`} className="font-semibold leading-snug text-ink">{c.title}</Link>
                      <p className="text-xs text-muted">{c.why_today}</p>
                    </div>
                  </div>
                </td>
                <td className="num text-right">{money(c.sell)}</td>
                <td className="num text-right">{money(c.supplier_price)}{!!c.supplier_ship && <span className="block text-xs text-muted">+{money(c.supplier_ship)} ship</span>}</td>
                <td className="num text-right text-muted">{money(c.duty)}</td>
                <td className="num text-right text-muted">{c.costs ? money(c.costs) : "—"}</td>
                <td className="text-right"><Profit card={c} /></td>
                <td className="num text-right">{c.locked ? <Link href="/pricing" className="underline">Pro</Link> : money(c.max_buy_price)}</td>
                <td>{c.locked ? <span className="text-muted">Pro</span> : <Safety level={c.safety ?? undefined} />}</td>
                <td className="text-center"><Stamp action={c.action} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Pick({ card, picked, onToggle }: { card: Card; picked: string[]; onToggle: (id: string) => void }) {
  const checked = picked.includes(card.id);
  return <input type="checkbox" aria-label={`Compare ${card.title}`} checked={checked} disabled={card.net === null || (!checked && picked.length >= MAX_COMPARE)}
                onChange={() => onToggle(card.id)} className="mt-1 h-4 w-4 accent-customs disabled:opacity-30" />;
}

function Profit({ card: c }: { card: Card }) {
  const amount = c.commission ?? c.net;
  return (
    <span className="num">
      <span className={`block text-base font-bold ${(amount ?? 0) > 0 ? "text-go" : "text-stop"}`}>{money(amount)}</span>
      <span className="block text-xs text-muted">{c.commission !== null ? "commission" : c.margin !== null && pct(c.margin)}</span>
    </span>
  );
}
