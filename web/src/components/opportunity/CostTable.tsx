import { money, pct } from "@/lib/format";
import type { Opportunity, Profit } from "@/lib/types";

export function CostTable({ profit: p, alternative, duty }: {
  profit: Profit; alternative: Opportunity["profit_alt"]; duty: Opportunity["duty"];
}) {
  return (
    <>
      <table className="w-full text-sm">
        <tbody>
          {p.lines.map((line) => (
            <tr key={line.key} className="border-b border-rule/60">
              <td className="px-5 py-2.5">
                {line.label}
                {line.key === "duty" && duty && (
                  <span className="block text-xs text-muted">
                    {duty.label}{duty.hts !== "—" && `, HTS ${duty.hts}`}{duty.high > 0 && `, ${pct(duty.low)} to ${pct(duty.high)}`}
                  </span>
                )}
              </td>
              <td className={`num px-5 py-2.5 text-right ${line.amount > 0 ? "font-bold" : "text-muted"}`}>{money(line.amount)}</td>
            </tr>
          ))}
          <tr className="bg-surface-sunken font-bold">
            <td className="px-5 py-3">You keep per sale</td>
            <td className={`num px-5 py-3 text-right text-lg ${p.net > 0 ? "text-go" : "text-stop"}`}>{money(p.net)}</td>
          </tr>
        </tbody>
      </table>
      <div className="grid grid-cols-2 divide-x divide-rule border-t border-rule">
        <Limit label="Pay the supplier at most" value={p.max_buy_price} target={p.target} />
        <Limit label="Pay for ads at most, per sale" value={p.max_ad_per_sale} target={p.target} />
      </div>
      {alternative && (
        <div className="flex items-center justify-between gap-4 border-t border-rule p-5 text-sm">
          <div>
            <p className="font-semibold">{alternative.sourcing === "us_warehouse" ? "From a US warehouse instead" : "Shipped from China instead"}</p>
            <p className="text-xs text-muted">
              {alternative.sourcing === "us_warehouse" ? "Duty already paid, at the higher supplier price set in your settings." : "Lower supplier price, but you pay import duty."}
            </p>
          </div>
          <span className={`num shrink-0 font-bold ${alternative.net > 0 ? "text-go" : "text-stop"}`}>{money(alternative.net)} per sale</span>
        </div>
      )}
    </>
  );
}

function Limit({ label, value, target }: { label: string; value: number; target: number }) {
  return (
    <div className="p-5">
      <p className="text-xs text-muted">{label}</p>
      <p className="num mt-0.5 text-xl font-extrabold">{value > 0 ? money(value) : "No price works"}</p>
      <p className="text-xs text-muted">to still keep {money(target)}</p>
    </div>
  );
}
