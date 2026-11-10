
import pandas as pd

from data.sector_data import (
    SECTORS,
    BENCHMARK,
)

from analysis.indicators import (
    load_sector_indicators,
)


PERIODS = (5, 10, 20, 60)


def calculate_relative_strength(sector, benchmark):
    # Align both instruments by trading date.
    aligned = pd.concat(
        [
            sector["close"].rename("sector"),
            benchmark["close"].rename("benchmark"),
        ],
        axis=1,
        join="inner",
    ).dropna().sort_index()

    if len(aligned) < max(PERIODS) + 1:
        return None

    result = {}

    for period in PERIODS:
        sector_return = (
            aligned["sector"].iloc[-1]
            / aligned["sector"].iloc[-period - 1]
            - 1
        ) * 100

        benchmark_return = (
            aligned["benchmark"].iloc[-1]
            / aligned["benchmark"].iloc[-period - 1]
            - 1
        ) * 100

        result[f"rs_{period}d"] = round(
            float(sector_return - benchmark_return),
            3,
        )

    # Relative performance trend:
    # Sector price divided by benchmark price.
    ratio = (
        aligned["sector"]
        / aligned["benchmark"]
    )

    result["rs_ratio"] = round(
        float(ratio.iloc[-1]), 5
    )

    result["rs_trend"] = (
        "improving"
        if ratio.iloc[-1] > ratio.iloc[-21]
        else "weakening"
    )

    return result


def rank_sectors():
    markets = load_sector_indicators()

    if BENCHMARK not in markets:
        raise ValueError(
            "SPY benchmark data is missing."
        )

    benchmark = markets[BENCHMARK]

    results = []

    for symbol, name in SECTORS.items():
        if symbol not in markets:
            continue

        sector = markets[symbol]

        strength = calculate_relative_strength(
            sector,
            benchmark,
        )

        if strength is None:
            continue

        latest = sector.iloc[-1]

        results.append({
            "symbol": symbol,
            "sector": name,
            "return_20d": round(
                float(latest["return_20d"]), 3
            ),
            "return_60d": round(
                float(latest["return_60d"]), 3
            ),
            **strength,
        })

    # Initial ranking uses 20-day relative
    # strength, matching our swing-trade horizon.
    results.sort(
        key=lambda x: x["rs_20d"],
        reverse=True,
    )

    return results


def main():
    print("\n===== SECTOR RELATIVE STRENGTH =====\n")

    results = rank_sectors()

    print(
        f"{'Rank':<5} "
        f"{'ETF':<6} "
        f"{'20D RS':>9} "
        f"{'60D RS':>9} "
        f"{'Trend':>12}"
    )

    print("-" * 48)

    for rank, item in enumerate(results, 1):
        print(
            f"{rank:<5} "
            f"{item['symbol']:<6} "
            f"{item['rs_20d']:>+8.2f}% "
            f"{item['rs_60d']:>+8.2f}% "
            f"{item['rs_trend']:>12}"
        )

    print("\nSector rankings complete.")


if __name__ == "__main__":
    main()
