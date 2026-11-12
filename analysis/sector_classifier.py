
import pandas as pd

from data.sector_data import (
    SECTORS,
    BENCHMARK,
)

from analysis.indicators import (
    load_sector_indicators,
)


def classify_rotation(rs20, momentum):
    if rs20 >= 0 and momentum >= 0:
        return "leading"

    if rs20 >= 0:
        return "weakening"

    if momentum >= 0:
        return "improving"

    return "lagging"


def classify_sectors():
    markets = load_sector_indicators()

    benchmark = markets[BENCHMARK]["close"]

    results = []

    for symbol, name in SECTORS.items():
        if symbol not in markets:
            continue

        sector = markets[symbol]["close"]

        aligned = pd.concat(
            [
                sector.rename("sector"),
                benchmark.rename("spy"),
            ],
            axis=1,
            join="inner",
        ).dropna().sort_index()

        if len(aligned) < 25:
            continue

        for period in (5, 20):
            aligned[f"rs_{period}d"] = (
                aligned["sector"].pct_change(period)
                - aligned["spy"].pct_change(period)
            ) * 100

        aligned["relative_momentum"] = (
            aligned["rs_5d"] / 5
            - aligned["rs_20d"] / 20
        )

        aligned["smoothed_momentum"] = (
            aligned["relative_momentum"]
            .rolling(5, min_periods=5)
            .mean()
        )

        latest = aligned.iloc[-1]

        if pd.isna(latest["smoothed_momentum"]):
            continue

        phase = classify_rotation(
            latest["rs_20d"],
            latest["smoothed_momentum"],
        )

        results.append({
            "symbol": symbol,
            "sector": name,
            "rs_5d": round(
                float(latest["rs_5d"]), 3
            ),
            "rs_20d": round(
                float(latest["rs_20d"]), 3
            ),
            "relative_momentum": round(
                float(latest["smoothed_momentum"]), 4
            ),
            "rotation_phase": phase,
        })

    results.sort(
        key=lambda item: item["rs_20d"],
        reverse=True,
    )

    return results


def main():
    print("\n===== SECTOR ROTATION CLASSIFIER =====\n")

    results = classify_sectors()

    print(
        f"{'ETF':<6}"
        f"{'20D RS':>10}"
        f"{'5D RS':>10}"
        f"{'Momentum':>12}"
        f"{'Phase':>14}"
    )

    print("-" * 52)

    for item in results:
        print(
            f"{item['symbol']:<6}"
            f"{item['rs_20d']:>+9.2f}%"
            f"{item['rs_5d']:>+9.2f}%"
            f"{item['relative_momentum']:>+12.4f}"
            f"{item['rotation_phase']:>14}"
        )


if __name__ == "__main__":
    main()
