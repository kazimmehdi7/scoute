import { Stamp } from "@/components/Stamp";
import { actionMeaning, money, pct } from "@/lib/format";
import type { Opportunity } from "@/lib/types";

const MARKETPLACES: Record<string, string> = { amazon: "Amazon", ebay: "eBay", aliexpress: "AliExpress" };

export function Summary({ opp, edited }: { opp: Opportunity; edited: boolean }) {
  const { sell, supplier, profit } = opp;
  return (
    <section className="panel mb-6 p-6">
      <div className="grid gap-6 md:grid-cols-[1fr_auto]">
        <div>
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span className="badge-neutral">{opp.category === "default" ? "Your search" : opp.category}</span>
            {opp.is_demo && <span className="badge-hold">Demo data</span>}
            {edited && <span className="badge-customs">Your numbers</span>}
            {opp.why_today}
          </p>
          <h2 className="mt-2 text-2xl leading-tight md:text-3xl">{sell.title}</h2>
          <p className="mt-2 text-sm leading-relaxed text-muted">{actionMeaning[opp.action]}</p>

          <ul className="mt-4 space-y-1.5 text-sm">
            {opp.verdict.reasons.map((r) => (
              <li key={r} className="flex items-start gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-customs" />{r}</li>
            ))}
            {opp.breakeven?.units && !edited && (
              <li className="flex items-start gap-2">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-customs" />
                {opp.breakeven.units.toLocaleString()} sales earn back your {money(opp.breakeven.budget)} test budget
              </li>
            )}
          </ul>

          {opp.assumptions.length > 0 && (
            <div className="mt-4 rounded border border-hold/30 bg-hold-tint p-3.5 text-sm">
              <p className="font-semibold">Check these before you order</p>
              <ul className="mt-1 list-disc space-y-1 pl-4">{opp.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
            </div>
          )}

          <div className="no-print mt-5 flex flex-wrap gap-2">
            {supplier?.url && <a className="btn-quiet text-xs" href={supplier.url} target="_blank" rel="noreferrer">Open supplier</a>}
            <a className="btn-quiet text-xs" href={sell.affiliate_url || sell.url} target="_blank" rel="noreferrer sponsored">
              View on {MARKETPLACES[sell.source] ?? sell.source}
            </a>
          </div>
        </div>

        <div className="flex flex-row items-start justify-between gap-4 border-t border-rule pt-4 md:flex-col md:items-end md:justify-start md:border-t-0 md:pt-0">
          <Stamp action={opp.action} size="lg" land />
          {profit && (
            <div className="text-right">
              <p className="text-xs text-muted">You keep per sale</p>
              <p className={`num text-4xl font-extrabold ${profit.net > 0 ? "text-go" : "text-stop"}`}>{money(profit.net)}</p>
              <p className="text-xs text-muted">{pct(profit.margin)} of the price · target {money(profit.target)}</p>
            </div>
          )}
        </div>
      </div>
      {profit && !opp.locked && <PriceBar profit={profit} />}
    </section>
  );
}

function PriceBar({ profit: p }: { profit: NonNullable<Opportunity["profit"]> }) {
  const parts = [
    { label: "Product, shipping and duty", amount: p.landed, color: "bg-customs" },
    { label: "Platform fees", amount: p.fees, color: "bg-customs/40" },
    { label: "Ads", amount: p.ads, color: "bg-hold" },
    { label: "Returns and buffer", amount: p.returns + p.buffer, color: "bg-rule-strong" },
    { label: "You keep", amount: p.net, color: "bg-go" },
  ];
  const total = Math.max(p.sell, parts.slice(0, 4).reduce((sum, x) => sum + x.amount, 0));   // a losing product costs more than its price
  return (
    <div className="mt-6 border-t border-rule pt-5">
      <p className="mb-2 text-sm font-semibold">Where the {money(p.sell)} goes</p>
      <div className="flex h-3 gap-0.5 overflow-hidden rounded" aria-hidden>
        {parts.filter((x) => x.amount > 0).map((x) => <div key={x.label} className={x.color} style={{ width: `${(x.amount / total) * 100}%` }} />)}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted">
        {parts.map((x) => (
          <li key={x.label} className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-sm ${x.amount < 0 ? "bg-stop" : x.color}`} />{x.label} <span className="num font-semibold text-ink">{money(x.amount)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
