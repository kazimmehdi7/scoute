"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { ErrorNote, Locked } from "@/components/Empty";
import { CostTable } from "@/components/opportunity/CostTable";
import { FailureMap } from "@/components/opportunity/FailureMap";
import { LaunchNotes } from "@/components/opportunity/LaunchNotes";
import { AffiliateCard, NoMatch } from "@/components/opportunity/NoProfit";
import { Edits, Simulator, toOverrides } from "@/components/opportunity/Simulator";
import { Summary } from "@/components/opportunity/Summary";
import { SupplierCard } from "@/components/opportunity/SupplierCard";
import { PriceCurve } from "@/components/PriceCurve";
import { Loading, Notice } from "@/components/ui";
import { api, errorText, withWs } from "@/lib/api";
import type { Calculation, Opportunity } from "@/lib/types";

const RECALC_DELAY_MS = 200;

export default function OpportunityPage() {
  const { id } = useParams<{ id: string }>();
  const { user, workspace } = useAuth();
  const [opp, setOpp] = useState<Opportunity | null>(null);
  const [calc, setCalc] = useState<Calculation | null>(null);
  const [edits, setEdits] = useState<Edits>({});
  const [tab, setTab] = useState<"costs" | "edit" | "launch">("costs");
  const [err, setErr] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef(0);
  const workspaceId = workspace?.id ?? null;

  const cancelPending = useCallback(() => {
    latest.current++;
    if (timer.current) clearTimeout(timer.current);
  }, []);

  useEffect(() => {
    if (!workspaceId) return;
    let current = true;
    setCalc(null);
    setEdits({});
    api<Opportunity>(withWs(`/opportunities/${id}`, workspaceId))
      .then((o) => { if (current) { setOpp(o); setErr(null); } })
      .catch((e) => { if (current) setErr(errorText(e)); });
    return () => { current = false; cancelPending(); };
  }, [id, workspaceId, cancelPending]);

  async function recalc(changes: Edits) {
    const request = ++latest.current;
    try {
      const result = await api<Calculation>(withWs(`/opportunities/${id}/recalc`, workspaceId),
        { method: "POST", body: { overrides: toOverrides(changes) } });
      if (request !== latest.current) return;   // a newer edit is already on its way
      setCalc(result);
      setErr(null);
    } catch (e) {
      if (request === latest.current) setErr(errorText(e));
    }
  }

  function edit(changes: Edits) {
    setEdits(changes);
    cancelPending();
    timer.current = setTimeout(() => recalc(changes), RECALC_DELAY_MS);
  }

  function reset() {
    cancelPending();
    setEdits({});
    setCalc(null);
  }

  async function track(where: "watchlist" | "sentinel", done: string) {
    try {
      const r = await api<{ already?: boolean }>(`/${where}`, {
        method: "POST", body: { opportunity_id: id, workspace_id: workspaceId, overrides: calc?.inputs ?? {} },
      });
      setNote(r.already ? "You are already tracking this product." : done);
      setErr(null);
    } catch (e) { setErr(errorText(e)); }
  }

  if (!opp) {
    return <AppShell title="Product">{err ? <ErrorNote message={err} /> : <Loading />}</AppShell>;
  }

  const canEdit = !!user?.limits.full_detail;
  const view = calc ? { ...opp, ...calc, action: calc.verdict.action } : opp;
  const { profit, failure, inputs } = view;
  const tabs = [
    ["costs", "Cost breakdown"],
    ...(canEdit && inputs ? [["edit", "Try your own numbers"]] : []),
    ...(opp.launch ? [["launch", "Keywords and ad ideas"]] : []),
  ] as ["costs" | "edit" | "launch", string][];

  return (
    <AppShell
      title="Product"
      actions={
        <div className="flex items-center gap-2">
          <Link href="/feed" className="btn-quiet hidden text-xs sm:inline-flex">Back to list</Link>
          {profit && (
            <>
              <button className="btn-quiet text-xs" onClick={() => track("watchlist", "Added to your watchlist. We check its prices every day.")}>Watch prices</button>
              <button className="btn-primary text-xs" onClick={() => track("sentinel", "Added to Margin Sentinel. Enter your real ad cost there.")}>Track ad costs</button>
            </>
          )}
        </div>
      }
    >
      <ErrorNote message={err} />
      {note && <Notice onDismiss={() => setNote(null)}>{note}</Notice>}
      <Summary opp={view} edited={!!calc} />

      {opp.action === "AFFILIATE" ? <AffiliateCard opp={opp} /> : !profit ? (
        opp.action === "NO_MATCH" && <NoMatch opp={opp} canEdit={canEdit} onCalculate={(form) => { setEdits(form); recalc(form); }} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-[1.15fr_1fr]">
          <section className="panel self-start overflow-hidden">
            <div className="flex overflow-x-auto border-b border-rule bg-surface-sunken text-sm font-semibold" role="tablist">
              {tabs.map(([key, label]) => (
                <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
                        className={`flex-1 whitespace-nowrap px-4 py-3 ${tab === key ? "border-b-2 border-customs bg-surface text-customs" : "text-muted hover:text-ink"}`}>
                  {label}
                </button>
              ))}
            </div>
            {tab === "costs" && (opp.locked ? <div className="p-5"><Locked what="The full cost breakdown" /></div>
              : <CostTable profit={profit} alternative={calc ? null : opp.profit_alt} duty={opp.duty} />)}
            {tab === "edit" && inputs && <Simulator inputs={inputs} edits={edits} changed={!!calc} onEdit={edit} onReset={reset} />}
            {tab === "launch" && opp.launch && <LaunchNotes launch={opp.launch} />}
          </section>
          <div className="space-y-6">
            {view.price_curve && (
              <section className="panel p-5">
                <h3 className="mb-2 font-bold">What should you charge?</h3>
                <PriceCurve points={view.price_curve} sell={profit.sell} target={profit.target} />
              </section>
            )}
            <FailureMap failure={failure} sell={profit.sell} />
            <SupplierCard supplier={opp.supplier} match={opp.match_confidence} />
          </div>
        </div>
      )}
    </AppShell>
  );
}
