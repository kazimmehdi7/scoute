import { money } from "@/lib/format";
import type { Inputs } from "@/lib/types";

/** What the user typed, keyed by input name. Percentages are typed as whole numbers. */
export type Edits = Record<string, string>;

const FIELDS = [
  { key: "sell", label: "Selling price", unit: "$", step: 0.5, min: 1 },
  { key: "supplier", label: "Supplier price", unit: "$", step: 0.25, min: 0 },
  { key: "ship", label: "Shipping to customer", unit: "$", step: 0.25, min: 0 },
  { key: "duty_rate", label: "Import duty rate", unit: "%", step: 0.5, min: 0, max: 100 },
  { key: "broker", label: "Customs / postal fee", unit: "$", step: 0.5, min: 0, max: 20 },
  { key: "ad_pct", label: "Ad cost, share of price", unit: "%", step: 1, min: 0, max: 60 },
  { key: "return_rate", label: "Return rate", unit: "%", step: 0.5, min: 0, max: 30 },
  { key: "target_pct", label: "Profit you want to keep", unit: "%", step: 1, min: 0, max: 50 },
];
const PERCENT = new Set(FIELDS.filter((f) => f.unit === "%").map((f) => f.key));

export function toOverrides(edits: Edits): Record<string, number> {
  return Object.fromEntries(Object.entries(edits).filter(([, v]) => v !== "" && Number.isFinite(Number(v)))
    .map(([k, v]) => [k, PERCENT.has(k) ? Number(v) / 100 : Number(v)]));
}

export function Simulator({ inputs, edits, changed, onEdit, onReset }: {
  inputs: Inputs; edits: Edits; changed: boolean; onEdit: (edits: Edits) => void; onReset: () => void;
}) {
  return (
    <div className="p-5">
      <div className="mb-4 flex items-start justify-between gap-4 text-sm">
        <p className="text-muted">Change any number. Profit and break points update as you go.</p>
        {changed && <button onClick={onReset} className="shrink-0 font-semibold text-customs underline">Reset</button>}
      </div>
      <div className="space-y-4">
        {FIELDS.map((f) => {
          const current = f.unit === "%" ? +(inputs[f.key] * 100).toFixed(1) : +inputs[f.key].toFixed(2);
          const value = edits[f.key] ?? String(current);
          // Dollar sliders reach three times the current value, so they suit a $5 and a $300 product alike.
          const max = f.max ?? Math.max(20, Math.ceil(Math.max(current, Number(value) || 0) / 10) * 30);
          const set = (v: string) => onEdit({ ...edits, [f.key]: v });
          return (
            <div key={f.key}>
              <div className="mb-1 flex items-center justify-between text-sm">
                <label htmlFor={`edit-${f.key}`} className="font-medium">{f.label}</label>
                <span className="num text-muted">{f.unit === "%" ? `${value || 0}%` : money(Number(value) || 0)}</span>
              </div>
              <div className="flex items-center gap-3">
                <input type="range" aria-label={`${f.label} slider`} min={f.min} max={max} step={f.step} value={Number(value) || 0}
                       onChange={(e) => set(e.target.value)} className="h-1.5 w-full cursor-pointer accent-customs" />
                <input id={`edit-${f.key}`} type="number" min={f.min} step="any" value={value} onChange={(e) => set(e.target.value)}
                       className="field num w-24 py-1 text-right" />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
