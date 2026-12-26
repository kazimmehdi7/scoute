"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "./AuthProvider";
import { api, auth, errorText } from "@/lib/api";

let demoMode: Promise<boolean> | undefined;
const isDemo = () => (demoMode ??= api<{ demo: boolean }>("/meta").then((m) => m.demo).catch(() => false));

/** Opens the app with a ready-made store, no sign-up. On a site with live data it is a sign-up link instead. */
export function DemoButton({ className = "btn-ink", hint }: { className?: string; hint?: string }) {
  const { user, refresh } = useAuth();
  const router = useRouter();
  const [demo, setDemo] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { isDemo().then(setDemo); }, []);

  async function open() {
    if (user) return router.push("/feed");
    setBusy(true);
    try {
      const { token } = await api<{ token: string }>("/auth/guest", { method: "POST" });
      auth.set(token);
      await refresh();
      router.push("/feed");
    } catch (e) {
      setErr(errorText(e));
      setBusy(false);
    }
  }

  if (demo === false && !user) return <Link href="/signup" className={className}>Create a free account</Link>;
  return (
    <span className={`inline-flex flex-col gap-2 ${demo === null ? "invisible" : ""}`}>
      <button className={className} onClick={open} disabled={busy}>{user ? "Open Scoute" : busy ? "Opening…" : "Open the live demo"}</button>
      {hint && !user && <span className="text-sm">{hint}</span>}
      {err && <span role="alert" className="text-sm font-semibold text-stop">{err}</span>}
    </span>
  );
}
