export type Action = "SOURCE" | "SOURCE_SMALL" | "WAIT" | "SKIP" | "NO_MATCH" | "AFFILIATE";
export type SafetyLevel = "HIGH" | "MEDIUM" | "LOW";

export type Brief = {
  mode: string; market: string; channel: string; sourcing: string; categories: string[];
  price_min: number; price_max: number; budget: number; min_margin: number; min_profit: number;
};

export type Workspace = {
  id: string; name: string; client_name: string; logo_url: string; is_default: boolean; brief: Brief; has_brief: boolean;
};

export type User = {
  id: string; email: string; name: string; plan: "free" | "pro" | "business"; email_verified: boolean;
  limits: {
    searches_per_day: number; feed_items: number; watch_items: number; sentinel_items: number;
    workspaces: number; categories: number; full_detail: boolean; reports: boolean;
  };
  settings: Record<string, number | boolean>; workspaces: Workspace[];
  demo: boolean; guest: boolean; billing_enabled: boolean; has_subscription: boolean;
};

export type Card = {
  id: string; title: string; category: string; image_url: string; action: Action; why_today: string;
  net: number | null; margin: number | null; sell: number | null; safety: SafetyLevel | null; is_demo: boolean;
  supplier_price: number | null; supplier_ship: number | null; duty: number | null; costs: number;
  commission: number | null; locked: boolean; max_buy_price?: number; max_ad_per_sale?: number;
};

export type Inputs = Record<string, number> & { channel: string };

/** Locked products only carry net, margin, sell and target. */
export type Profit = {
  net: number; margin: number; sell: number; target: number;
  landed: number; duty: number; broker: number; fees: number; ads: number; returns: number; buffer: number;
  max_buy_price: number; max_ad_per_sale: number; lines: { key: string; label: string; amount: number }[];
};

export type FailurePoint = {
  key: string; label: string; kind: "money" | "pct" | "pct_of_sell"; direction: "up" | "down";
  break_point: number | null; distance: number | null;
};
export type Failure = { safety: SafetyLevel; points: FailurePoint[]; biggest_risks: { label: string; drop: number }[] };
export type Verdict = { action: Action; reasons: string[] };
export type CurvePoint = { price: number; net: number };
export type Calculation = { inputs: Inputs; price_curve: CurvePoint[]; profit: Profit; failure: Failure; verdict: Verdict };

export type Listing = {
  source: string; title: string; url: string; affiliate_url?: string; price: number | null;
  shipping_cost: number | null; sold_count: number | null; rating: number | null;
};

export type Opportunity = {
  id: string; category: string; mode: string; action: Action; locked: boolean; is_demo: boolean; why_today: string;
  sell: Listing; supplier: Listing | null; match_confidence: number; assumptions: string[]; verdict: Verdict;
  inputs: Inputs | null; profit: Profit | null; profit_alt: (Profit & { sourcing: string }) | null; failure: Failure | null;
  duty: { label: string; hts: string; low: number; high: number } | null;
  launch: { keywords: string[]; angles: string[] } | null;
  affiliate: { rate: number; per_sale: number };
  price_curve?: CurvePoint[];
  breakeven?: { budget: number; units: number | null };
};

export type Alert = { id: string; kind: string; title: string; body: string; read: boolean; created_at: string };

export type WatchItem = {
  id: string; opportunity_id: string; title: string; history: { date: string; net: number }[] | null; last_checked: string | null;
  last: { net: number; safety: SafetyLevel; action: Action; sell: number; supplier: number; max_buy_price: number };
};

export type SentinelItem = {
  id: string; opportunity_id: string; title: string; sku: string; sell: number; supplier: number;
  reported_cpa: number | null; last_scanned_at: string; history: { date: string; net: number }[] | null;
  health: {
    threat_level: "CRITICAL" | "WARNING" | "STABLE" | "THRIVING"; net_profit: number; margin: number; max_cpa: number;
    cpa: number; cpa_reported: boolean; headroom: number; safety: SafetyLevel; reasons: string[]; recommendations: string[];
  };
};
export type SentinelData = {
  items: SentinelItem[]; kpis: { monitored: number; critical: number; warning: number; using_real_cpa: number };
};
