export function DemoBanner({ show }: { show?: boolean }) {
  if (!show) return null;
  return (
    <div className="no-print flex items-center gap-2 border-b border-hold/30 bg-hold-tint px-4 py-2 text-sm text-ink">
      <span className="badge-hold shrink-0">Demo</span>
      <span>These products and prices are samples, so you can try every feature. They are not live market data.</span>
    </div>
  );
}
