"""
Walk-forward training script for the optional supervised GBM enhancement.

Usage:
    python -m ml.train --tickers AAPL MSFT TSLA --output models/artifacts/scorer_v1.pkl

Note: The v1 baseline scorer in recommendation_engine.py is fully rule-based and
requires no training. This script trains a RandomForest to optionally enhance scoring
with supervised labels.
"""
from __future__ import annotations

import argparse
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import compute_features
from ml.infer import fetch_ohlcv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

FEATURE_COLS = [
    "momentum_5d",
    "momentum_21d",
    "momentum_63d",
    "vol_21d",
    "vol_63d",
    "sharpe_63d",
    "rsi_14",
    "bb_position",
    "volume_trend_5_21",
]

FORWARD_RETURN_DAYS = 21  # predict: will 21-day forward return be positive?


def _build_training_samples(
    ohlcv: pd.DataFrame,
    lookback: int = 252,
    step: int = 5,
) -> tuple[pd.DataFrame, pd.Series]:
    """
    Roll through OHLCV history, compute features at each step, and label
    whether the 21-day forward return is positive.

    Returns (X: DataFrame, y: Series) ready for sklearn.
    """
    close = ohlcv["Close"].dropna()
    rows = []
    labels = []

    min_start = lookback
    max_end = len(close) - FORWARD_RETURN_DAYS - 1

    if max_end <= min_start:
        logger.warning("Insufficient data for training: %d rows", len(close))
        return pd.DataFrame(), pd.Series(dtype=int)

    for i in range(min_start, max_end, step):
        window_df = ohlcv.iloc[max(0, i - lookback) : i].copy()
        try:
            feats = compute_features(window_df)
        except Exception:
            continue

        # Forward return label
        current_price = float(close.iloc[i])
        future_price = float(close.iloc[i + FORWARD_RETURN_DAYS])
        if current_price <= 0:
            continue
        fwd_return = future_price / current_price - 1
        label = 1 if fwd_return > 0 else 0

        row = {col: feats.get(col, 0.0) for col in FEATURE_COLS}
        rows.append(row)
        labels.append(label)

    X = pd.DataFrame(rows, columns=FEATURE_COLS).fillna(0.0)
    y = pd.Series(labels, dtype=int)
    return X, y


def train(tickers: list[str], output_path: Path, data_dir: Path = Path("data")) -> None:
    all_X: list[pd.DataFrame] = []
    all_y: list[pd.Series] = []

    for ticker in tickers:
        logger.info("Fetching OHLCV for %s ...", ticker)
        ohlcv = fetch_ohlcv(ticker, period="5y", demo_mode=False, data_dir=data_dir)
        if ohlcv is None or ohlcv.empty:
            logger.warning("No data for %s, skipping.", ticker)
            continue

        X, y = _build_training_samples(ohlcv)
        if X.empty:
            logger.warning("No training samples for %s.", ticker)
            continue

        logger.info("  %s: %d samples (positive rate: %.1f%%)", ticker, len(X), 100 * y.mean())
        all_X.append(X)
        all_y.append(y)

    if not all_X:
        logger.error("No training data collected. Aborting.")
        return

    X_all = pd.concat(all_X, ignore_index=True)
    y_all = pd.concat(all_y, ignore_index=True)

    logger.info("Total training samples: %d (positive rate: %.1f%%)", len(X_all), 100 * y_all.mean())

    # Walk-forward split: 80/20
    split_idx = int(len(X_all) * 0.8)
    X_train, X_test = X_all.iloc[:split_idx], X_all.iloc[split_idx:]
    y_train, y_test = y_all.iloc[:split_idx], y_all.iloc[split_idx:]

    # Build pipeline
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(
            n_estimators=200,
            max_depth=6,
            min_samples_leaf=20,
            random_state=42,
            n_jobs=-1,
        )),
    ])

    logger.info("Training RandomForest ...")
    pipeline.fit(X_train, y_train)

    # Evaluate
    y_pred = pipeline.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    logger.info("Test accuracy: %.3f", acc)
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, target_names=["down", "up"]))

    # Feature importances
    rf = pipeline.named_steps["clf"]
    importances = sorted(
        zip(FEATURE_COLS, rf.feature_importances_), key=lambda x: -x[1]
    )
    print("\nFeature Importances:")
    for feat, imp in importances:
        print(f"  {feat:<30} {imp:.4f}")

    # Save model
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as fh:
        pickle.dump({"pipeline": pipeline, "feature_cols": FEATURE_COLS, "accuracy": acc}, fh)
    logger.info("Model saved to %s", output_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train RF scorer for stock recommendations.")
    parser.add_argument(
        "--tickers", nargs="+", default=["AAPL", "MSFT", "TSLA", "GOOGL", "SPY"],
        help="Tickers to train on"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("models/artifacts/scorer_v1.pkl"),
        help="Output path for trained model pickle"
    )
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data"),
        help="Data directory for OHLCV cache"
    )
    args = parser.parse_args()
    train(tickers=args.tickers, output_path=args.output, data_dir=args.data_dir)


if __name__ == "__main__":
    main()
