"""Shapes of the data the API sends back. The frontend mirrors these in web/src/api.ts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

RiskProfile = Literal["conservative", "balanced", "aggressive"]
Action = Literal["add", "hold", "trim", "sell"]

DISCLAIMER = (
    "Educational project, not investment advice. The author is not registered with SEBI "
    "as an investment adviser or research analyst. Scores and forecasts come from simple "
    "historical statistics and can be badly wrong. Do your own research."
)


class Forecast(BaseModel):
    """Price range for one horizon: 5th percentile, median, 95th percentile."""

    low: float
    median: float
    high: float


class Holding(BaseModel):
    """A stock you already own, with what the model thinks you should do with it."""

    ticker: str
    shares: float
    avg_cost: float | None
    price: float | None  # None when no price data was found
    value: float | None
    weight: float | None  # share of total portfolio value, 0..1
    pnl_pct: float | None  # gain/loss vs avg_cost, e.g. 0.12 = +12%
    score: float | None
    action: Action | None


class Pick(BaseModel):
    """A new stock suggested for the budget."""

    ticker: str
    score: float
    price: float
    shares: int  # whole shares only
    cost: float
    features: dict[str, float]
    forecasts: dict[str, Forecast]  # keyed by horizon: "1m", "6m", "1y"
    explanation: str


class Result(BaseModel):
    as_of: str  # date of the latest price used
    risk_profile: RiskProfile
    budget: float
    invested: float
    cash_left: float
    holdings: list[Holding]
    picks: list[Pick]
    explained_by: Literal["template", "claude"]
    warnings: list[str]
    disclaimer: str = DISCLAIMER


class Job(BaseModel):
    id: str
    status: Literal["running", "done", "failed"]
    progress: int  # 0..100
    step: str  # human-readable description of the current step
    result: Result | None = None
    error: str | None = None
    created_at: datetime
