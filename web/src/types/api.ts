export type DetectionConfidence = "high" | "medium" | "low";
export type RegionBucket = "Americas" | "EMEA" | "APAC" | "Global";
export type Action = "buy" | "sell" | "hold" | "trim" | "add";
export type RiskProfile = "conservative" | "balanced" | "aggressive";
export type ExplanationMode = "template" | "llm_rag";
export type JobStatus = "pending" | "running" | "completed" | "failed";
export type ViewerJurisdictionSource = "manual" | "locale_hint" | "unspecified";

export interface Listing {
  symbol_as_requested: string;
  symbol_canonical: string;
  exchange_display_name: string;
  mic: string | null;
  country_code: string | null;
  region_bucket: RegionBucket;
  trading_currency: string;
  timezone: string;
  detection_confidence: DetectionConfidence;
  detection_notes: string | null;
}

export interface HorizonForecast {
  lower: number;
  median: number;
  upper: number;
  label: string;
  trading_days: number;
}

export interface ReasonEvidence {
  title: string;
  url: string;
  published_at: string | null;
}

export interface PortfolioHolding {
  ticker: string;
  shares: number;
  avg_cost: number | null;
  current_value: number | null;
  current_weight: number | null;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  listing: Listing;
}

export interface Recommendation {
  ticker: string;
  action: Action;
  score: number;
  expected_return_proxy: number;
  suggested_weight: number;
  suggested_shares: number;
  estimated_cost: number;
  listing: Listing;
  multi_horizon_forecasts: Record<string, HorizonForecast>;
  story: string;
  reason_evidence: ReasonEvidence[];
  explanation_mode: ExplanationMode;
}

export interface ViewerJurisdiction {
  country_code: string | null;
  source: ViewerJurisdictionSource;
}

export interface DisclosureSnippet {
  id: string;
  text: string;
}

export interface PortfolioListingSummary {
  currencies: string[];
  regions: string[];
  mixed_venues: boolean;
}

export interface LlmMeta {
  provider: string;
  model: string;
  rag_used: boolean;
  fallback_reason: string | null;
  llm_latency_ms: number | null;
}

export interface AnalyzeResult {
  disclaimer_version: string;
  explanation_mode: ExplanationMode;
  viewer_jurisdiction: ViewerJurisdiction;
  disclosure_snippets: DisclosureSnippet[];
  portfolio_holdings: PortfolioHolding[];
  recommendations: Recommendation[];
  portfolio_actions: Record<string, Action>;
  portfolio_listing_summary: PortfolioListingSummary;
  llm_meta: LlmMeta | null;
}

export interface ApiError {
  code: string;
  message: string;
  details: Array<{ field: string; message: string }>;
}

export interface JobRecord {
  job_id: string;
  status: JobStatus;
  progress_pct: number;
  result: AnalyzeResult | null;
  error: ApiError | null;
}

export interface CurrencyMeta {
  name: string;
  symbol: string;
  flag: string;
}

export interface FxRatesResponse {
  base: string;
  rates: Record<string, number>;
}

export interface AnalyzeParams {
  budget: number;
  num_stocks: number;
  num_recommendations: number;
  horizons: string[];
  use_llm_reasons: boolean;
  viewer_country_code: string | null;
  viewer_country_source: ViewerJurisdictionSource;
  risk_profile: RiskProfile;
  new_names_only: boolean;
}
