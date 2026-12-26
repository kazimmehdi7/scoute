import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="border-t border-rule">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-8 text-sm text-muted">
        <span>© {new Date().getFullYear()} Kazim Mehdi. Duty figures are estimates; confirm with a customs broker before importing.</span>
        <nav className="flex gap-5">
          <Link href="/how-it-is-built" className="text-muted">How it&apos;s built</Link>
          <Link href="/pricing" className="text-muted">Pricing</Link>
          <Link href="/terms" className="text-muted">Terms</Link>
          <Link href="/privacy" className="text-muted">Privacy</Link>
        </nav>
      </div>
    </footer>
  );
}
