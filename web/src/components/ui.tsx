"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { money } from "@/lib/format";

export function Logo({ href = "/", large = false }: { href?: string; large?: boolean }) {
  return (
    <Link href={href} className={`flex items-center gap-2 font-extrabold tracking-tight text-ink ${large ? "text-2xl" : "text-xl"}`}>
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-grad-customs text-sm text-white shadow-sm" aria-hidden>S</span>
      Scoute
    </Link>
  );
}

export function Loading({ children = "Loading…" }: { children?: React.ReactNode }) {
  return (
    <div role="status" className="flex items-center gap-3 py-16 text-sm text-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-rule border-t-customs" />
      {children}
    </div>
  );
}

export function Kpi({ label, value, note, accent = "rule-strong", tone = "text-ink" }: {
  label: string; value: React.ReactNode; note?: string; accent?: string; tone?: string;
}) {
  return (
    <div className="kpi-card" style={{ "--tile-accent": `var(--${accent})` } as React.CSSProperties}>
      <span className="text-xs font-semibold text-muted">{label}</span>
      <p className={`num mt-1 text-2xl font-extrabold ${tone}`}>{value}</p>
      {note && <p className="text-xs text-muted">{note}</p>}
    </div>
  );
}

export function Notice({ children, onDismiss }: { children: React.ReactNode; onDismiss?: () => void }) {
  return (
    <div role="status" className="mb-5 flex items-center justify-between gap-4 rounded-md border border-go/30 bg-go-tint px-4 py-3 text-sm text-ink">
      <span>{children}</span>
      {onDismiss && <button onClick={onDismiss} className="text-xs text-muted underline">Dismiss</button>}
    </div>
  );
}

/** Profit per sale over time, with a dashed zero line. */
export function Sparkline({ points }: { points: { net: number }[] | null }) {
  if (!points || points.length < 2) return <span className="text-xs text-muted">No history yet</span>;
  const [width, height, pad] = [110, 32, 4];
  const values = points.map((p) => p.net);
  const min = Math.min(...values, 0);
  const span = Math.max(...values, 1) - min;
  const y = (v: number) => height - pad - ((v - min) / span) * (height - pad * 2);
  const coords = values.map((v, i) => [pad + (i / (values.length - 1)) * (width - pad * 2), y(v)]);
  const change = values[values.length - 1] - values[0];
  const [lastX, lastY] = coords[coords.length - 1];
  return (
    <div className={`flex flex-col items-end ${change >= 0 ? "text-go" : "text-stop"}`}>
      <svg width={width} height={height} role="img" aria-label={`Profit per sale changed by ${money(change, true)} since tracking began`}>
        <line x1={2} x2={width - 2} y1={y(0)} y2={y(0)} stroke="var(--rule-strong)" strokeDasharray="2 2" />
        <polyline points={coords.map((c) => c.join(",")).join(" ")} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx={lastX} cy={lastY} r="2.5" fill="currentColor" />
      </svg>
      <span className="num text-xs font-semibold">{money(change, true)}</span>
    </div>
  );
}

/** Asks for a second click before doing something that can't be undone. */
export function ConfirmButton({ children, onConfirm }: { children: React.ReactNode; onConfirm: () => void }) {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (!armed) return;
    const t = setTimeout(() => setArmed(false), 4000);
    return () => clearTimeout(t);
  }, [armed]);
  return (
    <button onClick={() => (armed ? onConfirm() : setArmed(true))}
            className={`text-xs underline ${armed ? "font-semibold text-stop" : "text-muted hover:text-stop"}`}>
      {armed ? "Click again to confirm" : children}
    </button>
  );
}

/** Reload after a background job. Stops when the component goes away. */
export function useDelayed() {
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  return (fn: () => void, ms: number) => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(fn, ms);
  };
}
