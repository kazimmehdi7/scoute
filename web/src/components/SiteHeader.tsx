import Link from "next/link";
import { Logo } from "./ui";

export function SiteHeader() {
  return (
    <header className="border-b-2 border-ink bg-surface">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4 sm:px-6">
        <Logo />
        <nav className="flex items-center gap-4 text-sm font-medium sm:gap-6">
          <Link href="/how-it-is-built" className="hidden text-ink sm:inline">How it&apos;s built</Link>
          <Link href="/pricing" className="hidden text-ink sm:inline">Pricing</Link>
          <Link href="/login" className="text-ink">Log in</Link>
          <Link href="/signup" className="btn-primary">Create account</Link>
        </nav>
      </div>
    </header>
  );
}
