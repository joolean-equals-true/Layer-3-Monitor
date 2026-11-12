
import pandas as pd

from data.sector_data import (
    SECTORS,
    BENCHMARK,
)

from analysis.indicators import (
    load_sector_indicators,
)


HORIZONS = (10, 20, 30)


def analyze_seasonality(sector, benchmark):
    prices = pd.concat(
        [
            sector["close"].rename("sector"),
            benchmark["close"].rename("spy"),
        ],
        axis=1,
        join="inner",
    ).dropna().sort_index()

    for horizon in HORIZONS:
        prices[f"return_{horizon}d"] = (
            prices["sector"].shift(-horizon)
            / prices["sector"] - 1
        ) * 100

        prices[f"spy_{horizon}d"] = (
            prices["spy"].shift(-horizon)
            / prices["spy"] - 1
        ) * 100

        prices[f"excess_{horizon}d"] = (
            prices[f"return_{horizon}d"]
            - prices[f"spy_{horizon}d"]
        )

    prices["year"] = prices.index.year
    prices["month"] = prices.index.month

    # One observation per calendar month.
    # Uses the first available trading session.
    monthly = prices.groupby(
        ["year", "month"]
    ).head(1).copy()

    return monthly


def summarize_seasonality(monthly, horizon=30):
    return_column = f"return_{horizon}d"
    excess_column = f"excess_{horizon}d"

    summaries = []

    for month in range(1, 13):
        subset = monthly[
            monthly["month"] == month
        ].dropna(
            subset=[
                return_column,
                excess_column,
            ]
        )

        if subset.empty:
            continue

        summaries.append({
            "month": month,
            "samples": len(subset),
            "average_return": (
                subset[return_column].mean()
            ),
            "median_return": (
                subset[return_column].median()
            ),
            "positive_rate": (
                subset[return_column]
                .gt(0).mean() * 100
            ),
            "beat_spy_rate": (
                subset[excess_column]
                .gt(0).mean() * 100
            ),
            "average_excess": (
                subset[excess_column].mean()
            ),
        })

    return pd.DataFrame(summaries)


def main():
    print("\n===== SECTOR SEASONALITY =====\n")

    markets = load_sector_indicators()

    if BENCHMARK not in markets:
        raise ValueError("SPY data missing.")

    benchmark = markets[BENCHMARK]

    for symbol, name in SECTORS.items():
        if symbol not in markets:
            continue

        monthly = analyze_seasonality(
            markets[symbol],
            benchmark,
        )

        summary = summarize_seasonality(
            monthly,
            horizon=30,
        )

        print(f"\n{symbol} — {name}")

        print(
            f"{'Month':<7}"
            f"{'Years':>7}"
            f"{'Avg 30D':>11}"
            f"{'Median':>10}"
            f"{'Positive':>11}"
            f"{'Beat SPY':>11}"
        )

        print("-" * 57)

        for _, row in summary.iterrows():
            month_name = pd.Timestamp(
                year=2020,
                month=int(row["month"]),
                day=1,
            ).strftime("%b")

            print(
                f"{month_name:<7}"
                f"{int(row['samples']):>7}"
                f"{row['average_return']:>+10.2f}%"
                f"{row['median_return']:>+9.2f}%"
                f"{row['positive_rate']:>10.1f}%"
                f"{row['beat_spy_rate']:>10.1f}%"
            )

    print("\nSeasonality analysis complete.")


if __name__ == "__main__":
    main()
