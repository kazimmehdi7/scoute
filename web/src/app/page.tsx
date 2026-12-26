import Link from "next/link";
import { SiteFooter } from "@/components/SiteFooter";
import { Logo } from "@/components/ui";
import { money } from "@/lib/format";

// What Scoute calculates for this product in demo mode with the default settings.
const EXAMPLE = [
  ["Selling price on Amazon", 19.99],
  ["Supplier price, shipping included", -3.67],
  ["Import duty from China (estimate)", -1.38],
  ["Customs / postal fee", -1.0],
  ["Platform fees", -0.88],
  ["Ad cost per sale", -4.0],
  ["Returns allowance", -1.4],
  ["Uncertainty buffer", -1.0],
] as const;

export default function Landing() {
  const net = EXAMPLE.reduce((sum, [, amount]) => sum + amount, 0);
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-rule/0 bg-paper/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <Logo />
          <nav className="flex items-center gap-5 text-sm">
            <Link href="/pricing" className="text-muted hover:text-ink">Pricing</Link>
            <Link href="/login" className="text-muted hover:text-ink">Log in</Link>
            <Link href="/signup" className="btn-primary">Start free</Link>
          </nav>
        </div>
      </header>

      <section className="relative overflow-hidden bg-grad-mesh">
        <div className="mx-auto grid max-w-6xl gap-12 px-6 pb-20 pt-10 md:grid-cols-[1.1fr_1fr] md:pt-16">
          <div className="animate-slide-up">
            <h1 className="text-balance text-4xl font-extrabold leading-[1.08] md:text-[3.4rem]">
              Know if a product will make money before you spend a dollar on it.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted">
              Every morning Scoute lists products that still earn after import duty, platform fees, ads and returns.
              For each one you get the most you can pay your supplier, what would stop it making money, and an alert the day that changes.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/signup" className="btn-primary px-6 py-3 text-base">Start free</Link>
              <Link href="#how" className="btn-quiet px-6 py-3 text-base">How it works</Link>
            </div>
            <p className="mt-4 text-sm text-muted">Free plan: 3 opportunities a day and 5 product checks. No card needed.</p>
          </div>
          <figure className="panel-accent animate-pop-in self-start [animation-delay:120ms]">
            <div className="flex items-start justify-between gap-4 border-b border-rule px-5 py-4">
              <div>
                <p className="font-semibold">Silicone baking mat, set of 2</p>
                <p className="text-xs text-muted">Kitchen · sales rank 61 → 14 in 24 hours</p>
              </div>
              <span className="stamp stamp-lg stamp-land text-go">Source</span>
            </div>
            <table className="w-full text-sm">
              <tbody>
                {EXAMPLE.map(([label, v]) => (
                  <tr key={label} className="border-b border-rule/70">
                    <td className="px-5 py-2 text-muted">{label}</td>
                    <td className={`num px-5 py-2 text-right ${v > 0 ? "font-semibold" : ""}`}>{money(v)}</td>
                  </tr>
                ))}
                <tr>
                  <td className="px-5 py-3 font-bold">You keep per sale</td>
                  <td className="num px-5 py-3 text-right text-lg font-extrabold text-go">{money(net)}</td>
                </tr>
              </tbody>
            </table>
            <div className="grid grid-cols-2 border-t border-rule bg-surface-sunken text-sm">
              <div className="border-r border-rule px-5 py-3"><p className="text-xs text-muted">Pay the supplier at most</p><p className="num font-bold">$6.33</p></div>
              <div className="px-5 py-3"><p className="text-xs text-muted">Stops making money if price falls below</p><p className="num font-bold">$9.75</p></div>
            </div>
            <figcaption className="border-t border-rule px-5 py-2 text-xs text-muted">Sample product, not live data.</figcaption>
          </figure>
        </div>
      </section>

      <section id="how" className="border-y border-rule bg-surface">
        <div className="mx-auto max-w-6xl px-6 py-16">
          <h2 className="text-2xl font-bold">How it works</h2>
          <ol className="stagger mt-8 grid gap-8 md:grid-cols-4">
            {[
              ["Tell us what you sell", "Dropship, resell or affiliate. Your market, price range and categories."],
              ["Get today's list", "Products climbing Amazon's sales ranks, matched to suppliers, with every cost counted."],
              ["Check the room", "See the most you can pay, the highest ad cost you can afford, and what breaks the deal."],
              ["Watch it", "When a price, supplier cost or tariff moves your profit, we tell you before you reorder."],
            ].map(([h, b], i) => (
              <li key={h} className="group">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-customs-tint text-sm font-bold text-customs transition-transform group-hover:scale-110">{i + 1}</span>
                <p className="mt-3 font-semibold">{h}</p>
                <p className="mt-1 text-sm leading-relaxed text-muted">{b}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-16">
        <h2 className="text-2xl font-bold">Every verdict comes with its reasons</h2>
        <div className="stagger mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Source", "text-go", "Clears your profit target with room to spare."],
            ["Source small", "text-go", "Good numbers, but verify the supplier before a big order."],
            ["Wait", "text-hold", "Not enough profit today, demand is rising. We'll watch it."],
            ["Skip", "text-stop", "Loses money once duty, fees and ads are counted."],
          ].map(([a, c, t]) => (
            <div key={a} className="panel-hover p-5">
              <span className={`stamp text-sm ${c}`}>{a}</span>
              <p className="mt-3 text-sm leading-relaxed text-muted">{t}</p>
            </div>
          ))}
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
