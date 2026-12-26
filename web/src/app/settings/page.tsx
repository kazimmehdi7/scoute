"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { ErrorNote } from "@/components/Empty";
import { Notice } from "@/components/ui";
import { api, auth, errorText } from "@/lib/api";

const COSTS = [
  { key: "ad_cost_pct", max: 80, label: "Ad cost per sale", hint: "What you expect to spend on ads for each sale, as a share of the price." },
  { key: "target_profit_pct", max: 80, label: "Profit you want to keep", hint: "A product is only marked Source when it clears this." },
  { key: "buffer_pct", max: 30, label: "Uncertainty buffer", hint: "Set aside for surprises: price changes, chargebacks, damaged items." },
  { key: "us_warehouse_premium", max: 200, label: "US warehouse price premium", hint: "How much more suppliers with US stock charge than shipping from China." },
];

export default function SettingsPage() {
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { user } = useAuth();

  useEffect(() => {
    if (window.location.search.includes("upgraded")) setMessage("Thanks for upgrading. Your new plan is active within a minute.");
  }, []);

  /** Run an action, then show its message or the reason it failed. */
  async function run(action: () => Promise<string | void>) {
    setError(null);
    setMessage(null);
    try { setMessage((await action()) ?? null); } catch (e) { setError(errorText(e)); }
  }

  return (
    <AppShell title="Settings">
      <div className="max-w-2xl space-y-6">
        <ErrorNote message={error} />
        {message && <Notice onDismiss={() => setMessage(null)}>{message}</Notice>}
        {user && <><Preferences key={user.id} run={run} />{!user.guest && <><Plan run={run} /><Security run={run} /></>}</>}
      </div>
    </AppShell>
  );
}

type Run = (action: () => Promise<string | void>) => Promise<void>;

function Preferences({ run }: { run: Run }) {
  const { user, refresh } = useAuth();
  const [name, setName] = useState(user!.name);
  const [alerts, setAlerts] = useState(!!user!.settings.alert_email);
  const [costs, setCosts] = useState<Record<string, string>>(() =>
    Object.fromEntries(COSTS.map((c) => [c.key, String(+(Number(user!.settings[c.key]) * 100).toFixed(1))])));

  const save = (e: React.FormEvent) => {
    e.preventDefault();
    return run(async () => {
      const shares = Object.fromEntries(Object.entries(costs).map(([k, v]) => [k, Number(v) / 100]));
      await api("/me/settings", { method: "PATCH", body: { ...shares, alert_email: alerts, name } });
      await refresh();
      return "Saved. Your daily list and product pages now use these numbers.";
    });
  };

  return (
    <form onSubmit={save} className="panel space-y-5 p-5">
      <div>
        <h2 className="font-semibold">Your costs</h2>
        <p className="mt-1 text-sm text-muted">Used in every profit calculation. You can still change them for a single product.</p>
      </div>
      {COSTS.map((c) => (
        <div key={c.key}>
          <label className="label" htmlFor={c.key}>{c.label}</label>
          <div className="flex items-center gap-2">
            <input id={c.key} className="field num w-28" type="number" step="0.5" min="0" max={c.max} required
                   value={costs[c.key]} onChange={(e) => setCosts({ ...costs, [c.key]: e.target.value })} />
            <span className="text-sm text-muted">%</span>
          </div>
          <p className="hint">{c.hint}</p>
        </div>
      ))}
      <div className="space-y-4 border-t border-rule pt-5">
        <label className="block"><span className="label">Name</span><input className="field" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
        {!user!.guest && (
          <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={alerts} onChange={(e) => setAlerts(e.target.checked)} /> Email me when a tracked product changes
        </label>
        )}
      </div>
      <button className="btn-primary">Save settings</button>
    </form>
  );
}

function Plan({ run }: { run: Run }) {
  const { user } = useAuth();
  const openPortal = () => run(async () => {
    const { url } = await api<{ url: string }>("/billing/portal", { method: "POST" });
    window.location.href = url;
  });
  return (
    <section className="panel flex flex-wrap items-center justify-between gap-4 p-5">
      <div>
        <h2 className="font-semibold">Plan</h2>
        <p className="mt-1 text-sm text-muted">You are on the <strong className="capitalize text-ink">{user!.plan}</strong> plan.</p>
      </div>
      {user!.has_subscription ? <button className="btn-quiet" onClick={openPortal}>Manage billing</button> : <Link href="/pricing" className="btn-quiet">See plans</Link>}
    </section>
  );
}

function Security({ run }: { run: Run }) {
  const { user, refresh, logout } = useAuth();
  const [deleting, setDeleting] = useState(false);
  const [password, setPassword] = useState("");

  const resend = () => run(async () => {
    const r = await api<{ already_verified?: boolean; dev_verify_token?: string }>("/auth/resend-verification", { method: "POST" });
    if (r.already_verified) { await refresh(); return "Your email is already verified."; }
    if (r.dev_verify_token) return `Development mode, no email sender set up. Open /verify-email?token=${r.dev_verify_token}`;
    return "Verification email sent. Check your inbox.";
  });

  const logoutOthers = () => run(async () => {
    const { token } = await api<{ token: string }>("/auth/logout-all", { method: "POST" });
    auth.set(token);
    return "Logged out on every other device.";
  });

  const remove = (e: React.FormEvent) => {
    e.preventDefault();
    return run(async () => {
      await api("/me/delete", { method: "POST", body: { password } });
      logout();
    });
  };

  return (
    <section className="panel space-y-4 p-5 text-sm">
      <h2 className="text-base font-semibold">Account</h2>
      <p>
        {user!.email}{" "}
        {user!.email_verified ? <span className="text-go">Verified</span>
          : <><span className="text-stop">Not verified</span>. <button className="text-customs underline" onClick={resend}>Send the verification email again</button></>}
      </p>
      <div className="flex flex-wrap gap-3">
        <button className="btn-quiet" onClick={logoutOthers}>Log out other devices</button>
        {!deleting && <button className="btn-quiet text-stop" onClick={() => setDeleting(true)}>Delete account</button>}
      </div>
      {deleting && (
        <form onSubmit={remove} className="space-y-3 rounded border border-stop/30 bg-stop-tint p-4">
          <p>This permanently deletes your account, client workspaces, watchlist and alerts. Enter your password to confirm.</p>
          <label className="block"><span className="label">Password</span>
            <input className="field max-w-xs" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          <div className="flex gap-3">
            <button className="btn-danger">Delete my account</button>
            <button type="button" className="btn-quiet" onClick={() => { setDeleting(false); setPassword(""); }}>Cancel</button>
          </div>
        </form>
      )}
    </section>
  );
}
