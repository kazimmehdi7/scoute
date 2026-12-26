"use client";

import Link from "next/link";
import { useState } from "react";
import { Stamp, Safety } from "./Stamp";
import { money, pct } from "@/lib/format";
import type { Card } from "@/lib/types";

export function OpportunityTable({ items }: { items: Card[] }) {
  const [sortKey, setSortKey] = useState<"net" | "margin" | "sell" | "supplier">("net");
  const [sortAsc, setSortAsc] = useState(false);

  function handleSort(key: "net" | "margin" | "sell" | "supplier") {
    if (sortKey === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortKey(key);
      setSortAsc(false);
    }
  }

  // Products without the sorted number (no supplier yet) always go last.
  const value = (c: Card) => (sortKey === "net" ? c.commission ?? c.net : sortKey === "supplier" ? c.supplier_price : c[sortKey]);
  const sorted = [...items].sort((a, b) => {
    const [x, y] = [value(a), value(b)];
    if (x === null || y === null) return Number(x === null) - Number(y === null);
    return sortAsc ? x - y : y - x;
  });

  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between border-b border-rule bg-surface-sunken px-4 py-2.5 text-xs">
        <span className="font-semibold text-muted">
          {sorted.length} {sorted.length === 1 ? "product" : "products"}
        </span>
        <div className="flex items-center gap-1.5">
          <span className="text-muted">Sort by:</span>
          {(
            [
              ["net", "Profit"],
              ["margin", "Margin"],
              ["sell", "Price"],
              ["supplier", "Supplier"],
            ] as const
          ).map(([k, label]) => (
            <button
              key={k}
              onClick={() => handleSort(k)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium transition-all duration-150 ${
                sortKey === k
                  ? "bg-grad-customs text-white shadow-sm"
                  : "border border-rule bg-surface text-muted hover:border-rule-strong hover:text-ink"
              }`}
            >
              {label} {sortKey === k ? (sortAsc ? "↑" : "↓") : ""}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[920px] text-sm">
          <thead>
            <tr className="border-b border-rule bg-surface-sunken text-left text-xs font-semibold text-muted">
              <th className="px-4 py-3">Product</th>
              <th className="px-3 py-3 text-right">Price</th>
              <th className="px-3 py-3 text-right">Supplier</th>
              <th className="px-3 py-3 text-right">Duty / other costs</th>
              <th className="px-4 py-3 text-right">Profit / sale</th>
              <th className="px-4 py-3 text-left">Margin</th>
              <th className="px-3 py-3 text-right">Pay supplier at most</th>
              <th className="px-3 py-3 text-center">Safety</th>
              <th className="px-4 py-3 text-center">Verdict</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule/70">
            {sorted.map((c) => {
              const marginClamped = Math.max(0, Math.min(50, (c.margin || 0) * 100));
              const isProfitable = (c.commission ?? c.net ?? 0) > 0;

              return (
                <tr key={c.id} className="transition-colors hover:bg-customs-tint/40">
                  <td className="max-w-[320px] px-4 py-3.5">
                    <div className="flex items-start gap-3">
                      {c.image_url ? (
                        <img
                          src={c.image_url}
                          alt=""
                          className="h-10 w-10 shrink-0 rounded border border-rule bg-paper object-contain p-0.5"
                          loading="lazy"
                        />
                      ) : (
                        <div className="h-10 w-10 shrink-0 rounded panel-sunken flex items-center justify-center text-sm font-semibold text-muted uppercase">
                          {c.title.charAt(0)}
                        </div>
                      )}
                      <div className="min-w-0">
                        <Link
                          href={`/opportunity/${c.id}`}
                          className="block truncate font-semibold text-ink hover:text-customs hover:underline"
                          title={c.title}
                        >
                          {c.title}
                        </Link>
                        <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted">
                          <span className="capitalize">{c.category}</span>
                          <span>/</span>
                          <span className="truncate">{c.why_today}</span>
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="num px-3 py-3.5 text-right font-medium text-ink">
                    {money(c.sell)}
                  </td>
                  <td className="num px-3 py-3.5 text-right text-muted">
                    {c.supplier_price !== null ? (
                      <div>
                        <span className="font-medium text-ink">{money(c.supplier_price)}</span>
                        {c.supplier_ship ? (
                          <span className="block text-[11px] text-muted">
                            +{money(c.supplier_ship)} ship
                          </span>
                        ) : null}
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="num whitespace-nowrap px-3 py-3.5 text-right text-xs text-muted">
                    <div>
                      <span>Duty: {c.duty !== null && c.duty !== undefined ? money(c.duty) : "—"}</span>
                      <span className="block text-[11px] text-muted/80">
                        Other: {c.costs ? money(c.costs) : "—"}
                      </span>
                    </div>
                  </td>
                  <td className="num px-4 py-3.5 text-right">
                    <span
                      className={`text-base font-extrabold ${
                        isProfitable ? "text-go" : "text-stop"
                      }`}
                    >
                      {money(c.commission ?? c.net)}
                    </span>
                    {c.commission !== null ? <span className="block text-xs text-muted">commission</span>
                      : c.margin !== null && <span className="block text-xs font-medium text-muted">{pct(c.margin)}</span>}
                  </td>
                  <td className="px-4 py-3.5">
                    {c.margin !== null && (
                      <div className="w-24">
                        <div className="flex justify-between text-[10px] text-muted">
                          <span>0%</span>
                          <span>50%+</span>
                        </div>
                        <div className="mt-0.5 h-1.5 w-full overflow-hidden rounded-full bg-rule/60">
                          <div
                            style={{ width: `${(marginClamped / 50) * 100}%` }}
                            className={`h-full rounded-full transition-[width] duration-300 ${
                              c.margin >= 0.2
                                ? "bg-go"
                                : c.margin >= 0.1
                                ? "bg-hold"
                                : "bg-stop"
                            }`}
                          />
                        </div>
                      </div>
                    )}
                  </td>
                  <td className="num px-3 py-3.5 text-right font-medium">
                    {c.locked ? (
                      <Link href="/pricing" className="text-xs text-customs underline">
                        Pro
                      </Link>
                    ) : (
                      money(c.max_buy_price)
                    )}
                  </td>
                  <td className="px-3 py-3.5 text-center">
                    {c.locked ? (
                      <span className="text-xs text-muted">Pro</span>
                    ) : (
                      <Safety level={c.safety ?? undefined} />
                    )}
                  </td>
                  <td className="px-4 py-3.5 text-center">
                    <Stamp action={c.action} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
