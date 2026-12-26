import type { Metadata } from "next";
import Link from "next/link";
import { Calculator } from "@/components/Calculator";
import { DemoButton } from "@/components/DemoButton";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { Stamp } from "@/components/Stamp";
import { actionMeaning } from "@/lib/format";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const STEPS = [
  ["Say what you sell", "Your market, sales channel, categories and price range."],
  ["Read today's list", "Products climbing the sales ranks, each matched to a supplier with every cost counted."],
  ["Find the limits", "The most you can pay the supplier, the most you can spend on ads, and the price where profit ends."],
  ["Let it watch", "Prices and duty are checked every day. You hear about it when your profit moves."],
];

export default function Landing() {
  return (
    <>
      <SiteHeader />
      <main>
        <section className="bg-canary">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-12 sm:px-6 lg:grid-cols-[1fr_1.02fr] lg:gap-16 lg:py-16">
            <div>
              <h1 className="label-type text-[clamp(3.1rem,8.5vw,6.1rem)]">Will it make money?</h1>
              <p className="mt-6 max-w-md text-lg leading-relaxed">
                A $20 product can lose you money after duty, fees, ads and returns. Move the sliders and see. Scoute does this for
                rising products every day, before you order a single one.
              </p>
              <div className="mt-8 flex flex-wrap items-start gap-3">
                <DemoButton className="btn-ink px-6 py-3 text-base" hint="A sample store. No sign-up." />
                <Link href="/pricing" className="btn border-2 border-ink px-6 py-[10px] text-base text-ink hover:bg-ink hover:text-white">See pricing</Link>
              </div>
            </div>
            <Calculator />
          </div>
        </section>

        <section className="bg-surface">
          <div className="mx-auto grid max-w-6xl gap-10 px-5 py-16 sm:px-6 lg:grid-cols-[1fr_2fr]">
            <h2 className="label-type text-5xl">From idea to order</h2>
            <ol className="grid gap-x-10 gap-y-8 sm:grid-cols-2">
              {STEPS.map(([title, body], i) => (
                <li key={title} className="border-t-2 border-ink pt-3">
                  <h3 className="text-lg">{i + 1}. {title}</h3>
                  <p className="mt-1 leading-relaxed text-muted">{body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 py-16 sm:px-6">
          <h2 className="label-type text-5xl">One clear answer per product</h2>
          <dl className="mt-8 divide-y divide-rule-strong border-y border-rule-strong">
            {(["SOURCE", "SOURCE_SMALL", "WAIT", "SKIP"] as const).map((action) => (
              <div key={action} className="grid items-center gap-3 py-5 sm:grid-cols-[220px_1fr]">
                <dt><Stamp action={action} size="lg" /></dt>
                <dd className="leading-relaxed">{actionMeaning[action]}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="bg-ink text-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-5 py-14 sm:px-6">
            <h2 className="label-type max-w-2xl text-5xl">See what your next product really earns</h2>
            <DemoButton className="btn bg-canary px-6 py-3 text-base text-ink hover:bg-white" />
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
