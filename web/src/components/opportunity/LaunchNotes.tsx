"use client";
import { useState } from "react";
import type { Opportunity } from "@/lib/types";

export function LaunchNotes({ launch }: { launch: NonNullable<Opportunity["launch"]> }) {
  return (
    <div className="space-y-5 p-5 text-sm">
      <div>
        <div className="flex items-center justify-between">
          <h3 className="font-semibold">Keywords</h3>
          <Copy text={launch.keywords.join(", ")} />
        </div>
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {launch.keywords.map((k) => <li key={k} className="rounded bg-paper px-2.5 py-1">{k}</li>)}
        </ul>
      </div>
      {launch.angles.length > 0 && (
        <div>
          <h3 className="font-semibold">Ad ideas</h3>
          <ul className="mt-2 divide-y divide-rule">
            {launch.angles.map((a) => <li key={a} className="flex items-start justify-between gap-4 py-2.5"><span>{a}</span><Copy text={a} /></li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

function Copy({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* clipboard blocked: the text is still there to select */ }
  }
  return <button onClick={copy} className="shrink-0 text-xs font-semibold text-customs underline">{copied ? "Copied" : "Copy"}</button>;
}
