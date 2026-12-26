import type { Metadata } from "next";
import { DemoButton } from "@/components/DemoButton";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";

export const metadata: Metadata = {
  title: "How it's built",
  description: "The engineering behind Scoute: price voting, supplier matching, a pure profit engine and safe background jobs.",
};

const REPO = "https://github.com/kazimmehdi7/scoute";

const PROBLEMS = [
  {
    problem: "A page shows five prices. Which one is real?",
    answer: "Structured data, page selectors and text patterns each vote. Two that agree verify a price. If they disagree and nothing settles it, the price is thrown away and the user is told, because a wrong price is worse than none.",
    code: ["engine/app/extract/__init__.py", "Price voting"],
  },
  {
    problem: "How far can you trust an LLM with a price?",
    answer: "Only as a tie-breaker. It is called when the other methods disagree, and it picks a number from the prices they already found, so it can't make one up. Page text is treated as untrusted, and an hourly budget caps the calls. If it can't decide, no price is shown.",
    code: ["engine/app/extract/ai_check.py", "LLM tie-breaker"],
  },
  {
    problem: "Is this supplier selling the same thing?",
    answer: "Titles are broken into product type, size, material and pack count, then scored against each other. Costs are scaled to the same quantity, and below a 50% match Scoute asks for a supplier price instead of guessing.",
    code: ["engine/app/engine/matching.py", "Supplier matching"],
  },
  {
    problem: "At what point does this stop making money?",
    answer: "Profit is one pure function. A bisection solver runs it backwards to find where each input brings profit to zero. The page, the sliders, the alerts and the calculator on the home page all use that same function.",
    code: ["engine/app/engine/failure.py", "Break-point solver"],
  },
  {
    problem: "How do you run a daily job exactly once on several servers?",
    answer: "Every instance tries to take a PostgreSQL advisory lock, and only one gets it. Searches run on their own queue, so a customer never waits behind the nightly build.",
    code: ["engine/app/dlock.py", "Distributed lock"],
  },
  {
    problem: "A price falls 4% every day. When do you speak up?",
    answer: "Alerts compare with the numbers from the last alert, not from yesterday, so a slow slide still adds up to a warning. Numbers a user typed in are never overwritten.",
    code: ["engine/app/services/monitoring.py", "Monitoring"],
  },
];

const STACK = [
  ["Web", "Next.js, React and TypeScript in strict mode, Tailwind CSS. Charts are hand-written SVG."],
  ["API", "Python and FastAPI, with typed request validation and SQLAlchemy."],
  ["Data", "PostgreSQL in production, SQLite on a laptop, versioned migrations for both."],
  ["Quality", "Unit, API and browser tests on every push, plus linting, type checks and a dependency audit."],
  ["Running it", "Docker Compose with automatic HTTPS. Stripe for subscriptions, Resend for email."],
];

export default function HowItIsBuilt() {
  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-5 pb-20 pt-14 sm:px-6">
        <h1 className="label-type max-w-3xl text-[clamp(3rem,7vw,5rem)]">Six hard questions behind one number</h1>
        <p className="mt-6 max-w-2xl text-lg leading-relaxed text-muted">
          Scoute answers “what do I keep per sale?” I&apos;m Kazim Mehdi, and I built it as a full product: the data engine, the API, the
          interface, billing and deployment. These are the problems that took the most thought.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <DemoButton className="btn-primary px-5 py-3" />
          <a href={REPO} className="btn-quiet px-5 py-3">Read the code on GitHub</a>
        </div>

        <div className="mt-14 divide-y divide-rule-strong border-y-2 border-ink">
          {PROBLEMS.map(({ problem, answer, code: [path, label] }) => (
            <section key={path} className="grid gap-3 py-8 lg:grid-cols-[1fr_1.4fr] lg:gap-12">
              <h2 className="text-2xl leading-tight">{problem}</h2>
              <div>
                <p className="leading-relaxed">{answer}</p>
                <a href={`${REPO}/blob/main/${path}`} className="mt-3 inline-block text-sm font-semibold underline">{label} on GitHub</a>
              </div>
            </section>
          ))}
        </div>

        <h2 className="label-type mt-16 text-5xl">What it runs on</h2>
        <dl className="mt-6 grid gap-x-12 gap-y-6 sm:grid-cols-2">
          {STACK.map(([name, detail]) => <div key={name}><dt className="font-bold">{name}</dt><dd className="mt-1 leading-relaxed text-muted">{detail}</dd></div>)}
        </dl>
      </main>
      <SiteFooter />
    </>
  );
}
