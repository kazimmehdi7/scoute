import { Locked } from "@/components/Empty";
import { Safety } from "@/components/Stamp";
import { money, pct } from "@/lib/format";
import type { Failure, FailurePoint } from "@/lib/types";

function breakPoint(p: FailurePoint, sell: number): string {
  if (p.break_point === null) return "No limit found";
  if (p.kind === "money") return money(p.break_point);
  return p.kind === "pct_of_sell" ? money(p.break_point * sell) : pct(p.break_point, 1);
}

function tone(distance: number): [string, string] {
  if (distance < 0.1) return ["text-stop", "bg-stop"];
  return distance < 0.25 ? ["text-hold", "bg-hold"] : ["text-go", "bg-go"];
}

export function FailureMap({ failure, sell }: { failure: Failure | null; sell: number }) {
  return (
    <section className="panel overflow-hidden">
      <header className="flex items-center justify-between border-b border-rule bg-surface-sunken px-5 py-3">
        <div>
          <h3 className="font-bold">What would break it</h3>
          <p className="text-xs text-muted">The point where profit reaches zero, one change at a time</p>
        </div>
        {failure && <Safety level={failure.safety} />}
      </header>
      {!failure ? <div className="p-5"><Locked what="The break-point map" /></div> : (
        <div className="space-y-4 p-5 text-sm">
          {failure.points.map((p) => {
            const [text, bar] = tone(p.distance ?? 1);
            return (
              <div key={p.key}>
                <div className="flex justify-between gap-3">
                  <span>{p.label} {p.direction === "down" ? "falls below" : "rises above"}</span>
                  <span className="num font-bold">{breakPoint(p, sell)}</span>
                </div>
                {p.distance !== null && (
                  <div className="mt-1.5 flex items-center gap-3">
                    <div className="h-1.5 flex-1 overflow-hidden rounded bg-rule/60">
                      <div className={`h-full rounded ${bar}`} style={{ width: `${Math.min(100, p.distance * 100)}%` }} />
                    </div>
                    <span className={`num w-24 text-right text-xs font-semibold ${text}`}>{pct(p.distance)} away</span>
                  </div>
                )}
              </div>
            );
          })}
          {failure.biggest_risks.length > 0 && (
            <div className="rounded border border-stop/20 bg-stop-tint p-3.5">
              <p className="font-semibold">If one of these gets 10% worse</p>
              <ul className="mt-1 space-y-1">
                {failure.biggest_risks.map((r) => (
                  <li key={r.label} className="flex justify-between"><span>{r.label}</span><span className="num font-semibold text-stop">profit drops {pct(r.drop)}</span></li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
