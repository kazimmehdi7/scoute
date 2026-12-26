"use client";
import { useState } from "react";
import { Locked } from "@/components/Empty";
import { money, pct } from "@/lib/format";
import type { Opportunity } from "@/lib/types";
import type { Edits } from "./Simulator";

/** No supplier was matched, so the user can bring their own price. */
export function NoMatch({ opp, canEdit, onCalculate }: { opp: Opportunity; canEdit: boolean; onCalculate: (edits: Edits) => void }) {
  const [form, setForm] = useState<Edits>({});
  const fields = [
    ...(opp.sell.price ? [] : [["sell", "Selling price ($)", "29.99", true]]),
    ["supplier", "Supplier price ($)", "6.50", true],
    ["ship", "Shipping to customer ($)", "4.00", false],
  ] as [string, string, string, boolean][];
  return (
    <section className="panel max-w-xl p-6 text-sm">
      <h3 className="text-base font-bold">Add your supplier&apos;s price</h3>
      <p className="mt-1 text-muted">We found no supplier we could match with confidence. Enter a quote to see profit after duty, fees, ads and returns.</p>
      {!canEdit ? <div className="mt-4"><Locked what="Entering your own supplier price" /></div> : (
        <form className="mt-4 grid grid-cols-2 gap-3" onSubmit={(e) => { e.preventDefault(); onCalculate(form); }}>
          {fields.map(([key, label, placeholder, required]) => (
            <label key={key}>
              <span className="label">{label}</span>
              <input className="field num" type="number" min="0" step="0.01" placeholder={placeholder} required={required}
                     value={form[key] ?? ""} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
            </label>
          ))}
          <button className="btn-primary col-span-2">Calculate profit</button>
        </form>
      )}
    </section>
  );
}

export function AffiliateCard({ opp }: { opp: Opportunity }) {
  return (
    <section className="panel max-w-xl p-6 text-sm">
      <h3 className="text-base font-bold">What you earn</h3>
      <p className="num mt-2 text-3xl font-extrabold text-go">{money(opp.affiliate.per_sale)}</p>
      <p className="mt-1 text-muted">
        per sale, at an estimated {pct(opp.affiliate.rate, 1)} commission on {money(opp.sell.price)}. Your ad costs come out of this. Check the current rate in your affiliate account.
      </p>
    </section>
  );
}
