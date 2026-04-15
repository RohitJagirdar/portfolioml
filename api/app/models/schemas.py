from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ── Literal type aliases ────────────────────────────────────────────────────

DetectionConfidence = Literal["high", "medium", "low"]
RegionBucket = Literal["Americas", "EMEA", "APAC", "Global"]
Action = Literal["buy", "sell", "hold", "trim", "add"]
RiskProfile = Literal["conservative", "balanced", "aggressive"]
ExplanationMode = Literal["template", "llm_rag"]
JobStatus = Literal["pending", "running", "completed", "failed"]


# ── Core domain models ──────────────────────────────────────────────────────

class Listing(BaseModel):
    symbol_as_requested: str
    symbol_canonical: str
    exchange_display_name: str
    mic: str | None = None
    country_code: str | None = None
    region_bucket: RegionBucket = "Global"
    trading_currency: str = "USD"
    timezone: str = "America/New_York"
    detection_confidence: DetectionConfidence = "low"
    detection_notes: str | None = None


class HorizonForecast(BaseModel):
    lower: float
    median: float
    upper: float
    label: str
    trading_days: int


class ReasonEvidence(BaseModel):
    title: str
    url: str
    published_at: str | None = None


class PortfolioHolding(BaseModel):
    ticker: str
    shares: float
    avg_cost: float | None = None
    current_value: float | None = None
    current_weight: float | None = None
    unrealized_pnl: float | None = None
    unrealized_pnl_pct: float | None = None
    listing: Listing


class Recommendation(BaseModel):
    ticker: str
    action: Action
    score: float
    expected_return_proxy: float
    suggested_weight: float
    suggested_shares: float
    estimated_cost: float
    listing: Listing
    multi_horizon_forecasts: dict[str, HorizonForecast]
    story: str
    reason_evidence: list[ReasonEvidence] = Field(default_factory=list)
    explanation_mode: ExplanationMode = "template"


class ViewerJurisdiction(BaseModel):
    country_code: str | None = None
    source: Literal["manual", "locale_hint", "unspecified"] = "unspecified"


class DisclosureSnippet(BaseModel):
    id: str
    text: str


class PortfolioListingSummary(BaseModel):
    currencies: list[str]
    regions: list[str]
    mixed_venues: bool


class LlmMeta(BaseModel):
    provider: str
    model: str
    rag_used: bool = False
    fallback_reason: str | None = None
    llm_latency_ms: float | None = None


class AnalyzeResult(BaseModel):
    disclaimer_version: str = "1.0.0"
    explanation_mode: ExplanationMode
    viewer_jurisdiction: ViewerJurisdiction
    disclosure_snippets: list[DisclosureSnippet]
    portfolio_holdings: list[PortfolioHolding]
    recommendations: list[Recommendation]
    portfolio_actions: dict[str, Action]
    portfolio_listing_summary: PortfolioListingSummary
    llm_meta: LlmMeta | None = None


class JobRecord(BaseModel):
    job_id: str
    status: JobStatus
    progress_pct: int = 0
    result: AnalyzeResult | None = None
    error: dict | None = None
    created_at: datetime
    updated_at: datetime


# ── Error models ────────────────────────────────────────────────────────────

class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody


# ── Request / response models ───────────────────────────────────────────────

class SubmitJobResponse(BaseModel):
    job_id: str
    status: JobStatus
