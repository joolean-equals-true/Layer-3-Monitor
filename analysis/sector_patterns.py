import pandas as pd

from analysis.indicators import load_sector_indicators
from data.sector_data import SECTORS


def detect_patterns(df):
    """
    Identify technical patterns using only information
    available through the current completed daily bar.
    """
    data = df.copy().sort_index()

    required = {
        "close", "high", "low", "volume",
        "SMA20", "SMA50", "RSI14",
        "MACD_histogram", "ATR_pct",
        "relative_volume",
    }

    missing = required - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing indicator columns: {sorted(missing)}"
        )

    # Previous 20-session range, excluding today.
    data["previous_high_20"] = (
        data["high"].shift(1).rolling(20).max()
    )
    data["previous_low_20"] = (
        data["low"].shift(1).rolling(20).min()
    )

    data["range_width_pct"] = (
        (
            data["previous_high_20"]
            - data["previous_low_20"]
        )
        / data["close"]
    ) * 100

    # Compare current volatility with its recent history.
    data["atr_baseline"] = (
        data["ATR_pct"].shift(1).rolling(20).mean()
    )

    data["volatility_contracting"] = (
        data["ATR_pct"] < data["atr_baseline"] * 0.85
    )

    data["momentum_improving"] = (
        data["MACD_histogram"]
        > data["MACD_histogram"].shift(5)
    )

    # Consolidation: relatively narrow trading range
    # accompanied by contracting volatility.
    data["consolidation"] = (
        (data["range_width_pct"] <= 8.0)
        & data["volatility_contracting"]
    )

    # Possible accumulation: stable price, improving
    # momentum, and moderately elevated volume.
    data["accumulation_candidate"] = (
        (data["close"] >= data["SMA20"] * 0.97)
        & (data["close"] <= data["SMA20"] * 1.05)
        & data["momentum_improving"]
        & (data["RSI14"] >= 40)
        & (data["RSI14"] <= 65)
        & (data["relative_volume"] >= 1.1)
    )

    # Breakout above the previous trading range.
    data["breakout_candidate"] = (
        (data["close"] > data["previous_high_20"])
        & (data["close"] > data["SMA50"])
        & (data["RSI14"] >= 55)
        & (data["relative_volume"] >= 1.2)
    )

    return data


def classify_pattern(row):
    patterns = []

    if row["accumulation_candidate"]:
        patterns.append("accumulation_candidate")

    if row["consolidation"]:
        patterns.append("consolidation")

    if row["breakout_candidate"]:
        patterns.append("breakout_candidate")

    return patterns


def main():
    print("\n===== SECTOR TECHNICAL PATTERNS =====\n")

    markets = load_sector_indicators()

    print(
        f"{'ETF':<6}"
        f"{'RSI':>8}"
        f"{'Rel Vol':>10}"
        f"{'Range':>10}"
        f"{'Patterns':>32}"
    )

    print("-" * 66)

    for symbol in SECTORS:
        if symbol not in markets:
            continue

        analyzed = detect_patterns(markets[symbol])

        latest = analyzed.iloc[-1]

        patterns = classify_pattern(latest)

        print(
            f"{symbol:<6}"
            f"{latest['RSI14']:>8.1f}"
            f"{latest['relative_volume']:>10.2f}"
            f"{latest['range_width_pct']:>9.2f}%"
            f"{', '.join(patterns) if patterns else 'none':>32}"
        )

    print("\nPattern analysis complete.")


if __name__ == "__main__":
    main()