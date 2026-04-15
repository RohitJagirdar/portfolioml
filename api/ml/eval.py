"""
Walk-forward validation harness for GBM price forecast evaluation.

Usage:
    python -m ml.eval --universe config/universe.txt --output docs/eval_results.json

For each ticker and horizon, performs expanding-window walk-forward validation:
  - Train on first N days of history
  - Predict for next horizon_days
  - Roll forward and repeat
  - Reports MAPE, RMSE, and directional accuracy per horizon
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml.features import compute_features
from ml.infer import HORIZON_TRADING_DAYS, compute_gbm_forecasts, fetch_ohlcv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def _mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    mask = actual != 0
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])) * 100)


def _rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def _directional_accuracy(actual: np.ndarray, predicted: np.ndarray, baseline: np.ndarray) -> float:
    """Fraction of forecasts where direction (up/down vs baseline) matches actual."""
    actual_dir = np.sign(actual - baseline)
    pred_dir = np.sign(predicted - baseline)
    matches = actual_dir == pred_dir
    return float(matches.mean()) if len(matches) > 0 else float("nan")


def evaluate_ticker(
    ticker: str,
    ohlcv: pd.DataFrame,
    horizons: list[str],
    min_train_days: int = 252,
    step_days: int = 21,
) -> dict:
    """
    Run walk-forward evaluation for a single ticker.
    Returns dict: horizon → {mape, rmse, directional_accuracy, n_folds}
    """
    close = ohlcv["Close"].dropna()
    results: dict[str, dict] = {}

    for horizon in horizons:
        T = HORIZON_TRADING_DAYS.get(horizon, 21)
        actuals: list[float] = []
        medians: list[float] = []
        baselines: list[float] = []

        # Walk forward: start at min_train_days, step by step_days
        for i in range(min_train_days, len(close) - T, step_days):
            train_window = ohlcv.iloc[:i]
            try:
                forecasts = compute_gbm_forecasts(train_window, [horizon])
                median_forecast = forecasts[horizon]["median"]
            except Exception:
                continue

            actual_future = float(close.iloc[min(i + T, len(close) - 1)])
            baseline_price = float(close.iloc[i - 1])

            actuals.append(actual_future)
            medians.append(median_forecast)
            baselines.append(baseline_price)

        if len(actuals) < 3:
            results[horizon] = {
                "mape": None,
                "rmse": None,
                "directional_accuracy": None,
                "n_folds": len(actuals),
                "note": "insufficient folds",
            }
            continue

        a = np.array(actuals)
        p = np.array(medians)
        b = np.array(baselines)

        results[horizon] = {
            "mape": round(_mape(a, p), 4),
            "rmse": round(_rmse(a, p), 4),
            "directional_accuracy": round(_directional_accuracy(a, p, b), 4),
            "n_folds": len(actuals),
        }
        logger.info(
            "%s [%s]: MAPE=%.2f%% RMSE=%.2f DirAcc=%.1f%% (%d folds)",
            ticker, horizon,
            results[horizon]["mape"] or 0,
            results[horizon]["rmse"] or 0,
            100 * (results[horizon]["directional_accuracy"] or 0),
            len(actuals),
        )

    return results


def run_evaluation(
    universe: list[str],
    horizons: list[str],
    min_train_days: int,
    step_days: int,
    output_path: Path,
    data_dir: Path,
) -> dict:
    all_results: dict[str, dict] = {}

    for ticker in universe:
        logger.info("Evaluating %s ...", ticker)
        ohlcv = fetch_ohlcv(ticker, period="5y", demo_mode=False, data_dir=data_dir)
        if ohlcv is None or ohlcv.empty:
            logger.warning("No data for %s, skipping.", ticker)
            all_results[ticker] = {"error": "no data"}
            continue

        try:
            ticker_results = evaluate_ticker(ticker, ohlcv, horizons, min_train_days, step_days)
            all_results[ticker] = ticker_results
        except Exception as exc:
            logger.error("Evaluation failed for %s: %s", ticker, exc)
            all_results[ticker] = {"error": str(exc)}

    # Summary statistics across all tickers per horizon
    summary: dict[str, dict] = {}
    for horizon in horizons:
        mapes = [
            r[horizon]["mape"]
            for r in all_results.values()
            if isinstance(r, dict) and horizon in r and r[horizon].get("mape") is not None
        ]
        dir_accs = [
            r[horizon]["directional_accuracy"]
            for r in all_results.values()
            if isinstance(r, dict) and horizon in r and r[horizon].get("directional_accuracy") is not None
        ]
        summary[horizon] = {
            "mean_mape": round(float(np.mean(mapes)), 4) if mapes else None,
            "mean_directional_accuracy": round(float(np.mean(dir_accs)), 4) if dir_accs else None,
            "n_tickers": len(mapes),
        }

    output = {
        "metadata": {
            "universeSize": len(universe),
            "horizons": horizons,
            "minTrainDays": min_train_days,
            "stepDays": step_days,
        },
        "summary": summary,
        "by_ticker": all_results,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2)
    logger.info("Evaluation results saved to %s", output_path)

    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Walk-forward evaluation harness.")
    parser.add_argument(
        "--universe", type=Path, default=Path("config/universe.txt"),
        help="Text file with one ticker per line"
    )
    parser.add_argument(
        "--horizons", nargs="+", default=["1m", "6m", "1y"],
        help="Forecast horizons to evaluate"
    )
    parser.add_argument(
        "--min-train-days", type=int, default=252,
        help="Minimum trading days before first forecast"
    )
    parser.add_argument(
        "--step-days", type=int, default=21,
        help="Days between evaluation folds"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("docs/eval_results.json"),
        help="Output JSON file path"
    )
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data"),
        help="Data directory for OHLCV cache"
    )
    args = parser.parse_args()

    if not args.universe.exists():
        logger.error("Universe file not found: %s", args.universe)
        return

    with args.universe.open() as fh:
        universe = [line.strip().upper() for line in fh if line.strip() and not line.startswith("#")]

    logger.info("Loaded %d tickers from universe file.", len(universe))
    run_evaluation(
        universe=universe,
        horizons=args.horizons,
        min_train_days=args.min_train_days,
        step_days=args.step_days,
        output_path=args.output,
        data_dir=args.data_dir,
    )


if __name__ == "__main__":
    main()
