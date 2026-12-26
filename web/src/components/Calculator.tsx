"use client";
import { useEffect, useState } from "react";
import { Stamp } from "./Stamp";
import { api, errorText } from "@/lib/api";
import { money } from "@/lib/format";
import type { Failure, Profit, Verdict } from "@/lib/types";

type Result = { profit: Profit; failure: Failure; verdict: Verdict };

const FIELDS = [
  { key: "sell", label: "You sell it for", unit: "$", max: 100, step: 0.5 },
  { key: "supplier", label: "Supplier charges", unit: "$", max: 50, step: 0.25 },
  { key: "ship", label: "Shipping", unit: "$", max: 20, step: 0.25 },
  { key: "ads", label: "Ads, share of price", unit: "%", max: 60, step: 1 },
] as const;

const EXAMPLES = [
  { name: "Silicone baking mat", sell: 19.99, supplier: 3.67, ship: 0, ads: 20 },
  { name: "Dog harness", sell: 25.99, supplier: 7.3, ship: 0, ads: 20 },
  { name: "Cotton throw blanket", sell: 24.99, supplier: 9.5, ship: 4, ads: 25 },
];

/** Live and unauthenticated: the numbers come from the same engine as the app. */
export function Calculator() {
  const [form, setForm] = useState(EXAMPLES[0]);
  const [result, setResult] = useState<Result | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!(form.sell > 0)) return;
    let current = true;
    const timer = setTimeout(() => {
      api<Result>("/calculate", { method: "POST", body: { title: form.name, sell: form.sell, supplier: form.supplier, ship: form.ship, ad_pct: form.ads / 100 } })
        .then((r) => { if (current) { setResult(r); setErr(null); } })
        .catch((e) => { if (current) setErr(errorText(e)); });
    }, 120);
    return () => { current = false; clearTimeout(timer); };
  }, [form]);

  const p = result?.profit;
  const floor = result?.failure.points.find((x) => x.key === "sell")?.break_point;
  const costs: [string, number | undefined][] = [
    ["Supplier and shipping", p && p.landed - (p.duty + p.broker)], ["Import duty and postal fee", p && p.duty + p.broker],
    ["Platform fees", p?.fees], ["Ads", p?.ads], ["Returns and buffer", p && p.returns + p.buffer],
  ];

  return (
    <div className="torn bg-surface text-ink" id="calculator">
      <div className="flex min-h-[92px] items-center justify-between gap-4 border-b-2 border-ink px-5 py-4">
        <label className="min-w-0 flex-1 text-xs text-muted">
          Product
          <input className="block w-full border-0 bg-transparent p-0 text-base font-bold sm:text-lg text-ink focus:outline-none" value={form.name} maxLength={80}
                 onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        {result && <Stamp key={result.verdict.action} action={result.verdict.action} size="lg" land />}
      </div>

      <div className="grid border-b-2 border-ink sm:grid-cols-2">
        {FIELDS.map((f, i) => (
          <div key={f.key} className={`px-5 py-3 ${i < 3 ? "border-b border-rule" : ""} ${i >= 2 ? "sm:border-b-0" : ""} ${i % 2 === 0 ? "sm:border-r" : ""}`}>
            <div className="flex items-baseline justify-between">
              <label htmlFor={`calc-${f.key}`} className="text-sm">{f.label}</label>
              <span className="num font-bold">{f.unit === "$" ? money(form[f.key]) : `${form[f.key]}%`}</span>
            </div>
            <input id={`calc-${f.key}`} type="range" min={f.key === "sell" ? 1 : 0} max={f.max} step={f.step} value={form[f.key]}
                   onChange={(e) => setForm({ ...form, [f.key]: Number(e.target.value) })} className="mt-2 w-full accent-customs" />
          </div>
        ))}
      </div>

      <dl className="px-5 pt-3 text-sm">
        {costs.map(([label, amount]) => (
          <div key={label} className="flex justify-between py-1"><dt className="text-muted">{label}</dt><dd className="num">{amount === undefined ? "…" : money(-amount)}</dd></div>
        ))}
        <div className="mt-2 flex items-baseline justify-between border-t-2 border-ink pt-3" aria-live="polite">
          <dt className="font-bold">{p && p.net < 0 ? "You lose per sale" : "You keep per sale"}</dt>
          <dd className={`num text-4xl font-extrabold ${p && p.net <= 0 ? "text-stop" : "text-go"}`}>{p ? money(Math.abs(p.net)) : "…"}</dd>
        </div>
      </dl>
      <p className="min-h-[3.25rem] px-5 pb-4 pt-1 text-sm text-muted">
        {err ?? (p && p.net > 0 && floor ? `Stops making money below ${money(floor)}. ` : "")}
        {!err && p && (p.max_buy_price > 0 ? `Pay the supplier at most ${money(p.max_buy_price)} to keep a 15% profit.` : "No supplier price makes this work.")}
      </p>
      <div className="flex flex-wrap gap-x-4 gap-y-1 border-t border-rule px-5 py-3 text-sm">
        <span className="text-muted">Try</span>
        {EXAMPLES.map((x) => <button key={x.name} onClick={() => setForm(x)} className="font-semibold text-customs underline">{x.name}</button>)}
      </div>
    </div>
  );
}
