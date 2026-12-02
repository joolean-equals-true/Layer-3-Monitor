
from functools import lru_cache

import pandas as pd

from data.sector_data import (
    get_sector_data,
    SYMBOLS,
)


def calculate_indicators(df):
    df = df.copy().sort_index()

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    # Moving averages
    for period in (20, 50, 200):
        df[f"SMA{period}"] = (
            close.rolling(period).mean()
        )

    # Price momentum
    for period in (5, 10, 20, 60):
        df[f"return_{period}d"] = (
            close.pct_change(period) * 100
        )

    # RSI (14 periods)
    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    avg_loss = losses.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    rs = avg_gain / avg_loss
    df["RSI14"] = 100 - (100 / (1 + rs))

    df.loc[
        (avg_loss == 0) & (avg_gain > 0),
        "RSI14",
    ] = 100

    df.loc[
        (avg_gain == 0) & (avg_loss > 0),
        "RSI14",
    ] = 0

    df.loc[
        (avg_gain == 0) & (avg_loss == 0),
        "RSI14",
    ] = 50

    # MACD
    ema12 = close.ewm(
        span=12, adjust=False
    ).mean()

    ema26 = close.ewm(
        span=26, adjust=False
    ).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_signal"] = df["MACD"].ewm(
        span=9, adjust=False
    ).mean()

    df["MACD_histogram"] = (
        df["MACD"] - df["MACD_signal"]
    )

    # Average True Range
    previous_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    df["ATR14"] = true_range.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    df["ATR_pct"] = (
        df["ATR14"] / close * 100
    )

    # Relative volume
    df["volume_SMA20"] = (
        volume.rolling(20).mean()
    )

    df["relative_volume"] = (
        volume / df["volume_SMA20"]
    )

    return df


@lru_cache(maxsize=1)
def load_sector_indicators():
    """Download bars and compute indicators once per run.

    rank_sectors(), classify_sectors() and build_rotation_assessments()
    all call this; the cache makes it one Alpaca download instead of
    three. Callers only read the returned DataFrames.
    """
    market_data = get_sector_data()

    if market_data.empty:
        return {}

    results = {}

    available = set(
        market_data.index.get_level_values(
            "symbol"
        )
    )

    for symbol in SYMBOLS:
        if symbol not in available:
            continue

        df = market_data.xs(
            symbol,
            level="symbol",
        )

        results[symbol] = calculate_indicators(
            df
        )

    return results


def main():
    print("\n===== SECTOR INDICATORS =====\n")

    results = load_sector_indicators()

    for symbol, df in results.items():
        latest = df.iloc[-1]

        print(
            f"{symbol:<5} "
            f"Close: {latest['close']:>8.2f} "
            f"RSI: {latest['RSI14']:>6.2f} "
            f"20D: {latest['return_20d']:>7.2f}% "
            f"60D: {latest['return_60d']:>7.2f}%"
        )

    print("\nIndicator calculations complete.")


if __name__ == "__main__":
    main()
