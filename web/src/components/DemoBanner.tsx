import Link from "next/link";

export function DemoBanner({ show, guest }: { show?: boolean; guest?: boolean }) {
  if (!show) return null;
  return (
    <p className="no-print bg-canary px-4 py-2 text-sm text-ink">
      <strong>Demo data.</strong> These products and prices are samples, not live market data.
      {guest && <> This store is deleted after a day. <Link href="/signup" className="font-semibold text-ink underline">Create an account</Link></>}
    </p>
  );
}
