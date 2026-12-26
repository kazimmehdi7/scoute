import { money, pct } from "@/lib/format";
import type { Listing } from "@/lib/types";

export function SupplierCard({ supplier: s, match }: { supplier: Listing | null; match: number }) {
  if (!s) return null;
  const shipping = s.shipping_cost === 0 ? "free shipping" : s.shipping_cost ? `${money(s.shipping_cost)} shipping` : "shipping not shown";
  return (
    <section className="panel p-5 text-sm">
      <header className="flex items-center justify-between">
        <h3 className="font-bold">Best supplier match</h3>
        <span className={match >= 0.75 ? "badge-go" : "badge-hold"}>{pct(match)} match</span>
      </header>
      <p className="mt-3 font-medium">{s.title}</p>
      <p className="mt-1 text-muted">
        {[money(s.price), shipping, s.sold_count && `${s.sold_count.toLocaleString()} sold`, s.rating && `rated ${s.rating}`].filter(Boolean).join(" · ")}
      </p>
      <p className="mt-3 text-xs text-muted">Matched by name, size and pack count. Compare the photos before ordering.</p>
    </section>
  );
}
