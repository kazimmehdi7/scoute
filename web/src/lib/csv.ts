import type { Card } from "./types";

const COLUMNS: [string, (c: Card) => string | number | null | undefined][] = [
  ["Product", (c) => c.title], ["Category", (c) => c.category], ["Verdict", (c) => c.action], ["Selling price", (c) => c.sell],
  ["Supplier price", (c) => c.supplier_price], ["Duty", (c) => c.duty], ["Other costs", (c) => c.costs], ["Profit per sale", (c) => c.net],
  ["Margin", (c) => c.margin], ["Pay supplier at most", (c) => c.max_buy_price], ["Safety", (c) => c.safety],
];

function cell(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return String(value);
  // Product titles come from other sites: a leading = + - @ would run as a formula in a spreadsheet.
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return `"${safe.replace(/"/g, '""')}"`;
}

export function downloadCsv(items: Card[], filename: string) {
  const rows = [COLUMNS.map(([name]) => cell(name)), ...items.map((c) => COLUMNS.map(([, read]) => cell(read(c))))];
  const url = URL.createObjectURL(new Blob(["\ufeff" + rows.map((r) => r.join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: filename });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
