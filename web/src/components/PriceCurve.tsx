"use client";
import { useState } from "react";
import { money } from "@/lib/format";
import type { CurvePoint } from "@/lib/types";

const W = 460, H = 230, LEFT = 46, RIGHT = 14, TOP = 26, BOTTOM = 30;

/** Profit per sale at every selling price from a quarter to 1.75 times today's. Hover, touch or use the arrow keys to read it. */
export function PriceCurve({ points, sell, target }: { points: CurvePoint[]; sell: number; target?: number }) {
  const [active, setActive] = useState<number | null>(null);
  const min = Math.min(0, ...points.map((p) => p.net));
  const max = Math.max(1, ...points.map((p) => p.net));
  const [first, last] = [points[0].price, points[points.length - 1].price];
  const x = (price: number) => LEFT + ((price - first) / (last - first)) * (W - LEFT - RIGHT);
  const y = (net: number) => TOP + ((max - net) / (max - min)) * (H - TOP - BOTTOM);
  const nearest = (price: number) => points.reduce((best, p, i) => (Math.abs(p.price - price) < Math.abs(points[best].price - price) ? i : best), 0);

  const today = nearest(sell);
  const shown = points[active ?? today];
  const line = points.map((p) => `${x(p.price)},${y(p.net)}`).join(" ");
  const crossing = points.findIndex((p, i) => i > 0 && p.net > 0 && points[i - 1].net <= 0);
  const [before, after] = [points[crossing - 1], points[crossing]];
  const breakEven = crossing > 0 ? before.price + (-before.net / (after.net - before.net)) * (after.price - before.price) : null;
  const targetPoint = target === undefined ? undefined : points.find((p) => p.net >= target);

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setActive(nearest(first + ((px - LEFT) / (W - LEFT - RIGHT)) * (last - first)));
  }

  function key(e: React.KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    e.preventDefault();
    setActive(Math.min(points.length - 1, Math.max(0, (active ?? today) + step)));
  }

  const summary = `Profit per sale by selling price. ${breakEven ? `Break-even at about ${money(breakEven)}. ` : ""}Today ${money(sell)}.`;
  return (
    <figure>
      <p className="num text-sm" aria-live="polite">
        Sell at <strong>{money(shown.price)}</strong>, {shown.net >= 0 ? "keep" : "lose"}{" "}
        <strong className={shown.net >= 0 ? "text-go" : "text-stop"}>{money(Math.abs(shown.net))}</strong> per sale
        {active === null || active === today ? <span className="text-muted"> (today&apos;s price)</span> : null}
      </p>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full touch-pan-y" role="slider" tabIndex={0} aria-label={summary}
           aria-valuemin={first} aria-valuemax={last} aria-valuenow={shown.price} aria-valuetext={`${money(shown.price)}: ${money(shown.net)} per sale`}
           onPointerMove={move} onPointerDown={move} onPointerLeave={() => setActive(null)} onKeyDown={key} onBlur={() => setActive(null)}>
        {[max, 0].map((v) => (
          <g key={v}>
            <line x1={LEFT} x2={W - RIGHT} y1={y(v)} y2={y(v)} className={v === 0 ? "stroke-muted" : "stroke-rule"} strokeWidth="1" />
            <text x={LEFT - 8} y={y(v) + 4} textAnchor="end" className="num fill-muted text-[11px]">{money(v).replace(".00", "")}</text>
          </g>
        ))}
        {breakEven && (
          <g>
            <line x1={x(breakEven)} x2={x(breakEven)} y1={y(0) - 5} y2={y(0) + 5} className="stroke-ink" strokeWidth="2" />
            <text x={x(breakEven) - 8} y={y(0) - 10} textAnchor="end" className="num fill-ink text-[12px] font-semibold">Break-even {money(breakEven)}</text>
          </g>
        )}
        <polyline points={line} fill="none" stroke="var(--customs)" strokeWidth="2" strokeLinejoin="round" />
        <line x1={x(shown.price)} x2={x(shown.price)} y1={TOP} y2={H - BOTTOM} className="stroke-rule-strong" strokeWidth="1" />
        <circle cx={x(shown.price)} cy={y(shown.net)} r="5" fill="var(--customs)" stroke="#fff" strokeWidth="2" />
        {[first, sell, last].map((price, i) => (
          <text key={i} x={x(price)} y={H - 10} textAnchor={["start", "middle", "end"][i] as "start"} className="num fill-muted text-[11px]">{money(price)}</text>
        ))}
      </svg>
      {targetPoint && <figcaption className="text-xs text-muted">You reach your {money(target)} target from about {money(targetPoint.price)}. Ad cost stays the same share of the price.</figcaption>}
    </figure>
  );
}
