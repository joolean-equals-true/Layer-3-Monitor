
import pandas as pd

from analysis.historical_transitions import (
    analyze_sector,
)

from analysis.indicators import (
    load_sector_indicators,
)

from data.sector_data import (
    SECTORS,
    BENCHMARK,
)


HORIZONS = (5, 10, 20, 30)

PHASES = (
    "leading",
    "weakening",
    "improving",
    "lagging",
)


def analyze_persistence(history):
    history = history.sort_index().copy()

    for horizon in HORIZONS:
        future_phase = history["phase"].shift(-horizon)

        history[f"same_phase_{horizon}d"] = (
            history["phase"] == future_phase
        )

        history[f"leading_{horizon}d"] = (
            future_phase == "leading"
        )

        history[f"positive_{horizon}d"] = (
            history[f"future_return_{horizon}d"] > 0
        )

        history[f"beat_spy_{horizon}d"] = (
            history[f"future_excess_{horizon}d"] > 0
        )

    return history


def summarize_persistence(history, horizon):
    valid = history.dropna(
        subset=[
            "phase",
            f"future_return_{horizon}d",
            f"future_excess_{horizon}d",
        ]
    )

    results = []

    for phase in PHASES:
        subset = valid[valid["phase"] == phase]

        if subset.empty:
            continue

        results.append({
            "phase": phase,
            "samples": len(subset),
            "same_phase": (
                subset[f"same_phase_{horizon}d"]
                .mean() * 100
            ),
            "leading": (
                subset[f"leading_{horizon}d"]
                .mean() * 100
            ),
            "positive": (
                subset[f"positive_{horizon}d"]
                .mean() * 100
            ),
            "beat_spy": (
                subset[f"beat_spy_{horizon}d"]
                .mean() * 100
            ),
            "average_return": (
                subset[f"future_return_{horizon}d"].mean()
            ),
        })

    return pd.DataFrame(results)


def main():
    print("\n===== MOMENTUM PERSISTENCE =====")

    markets = load_sector_indicators()
    benchmark = markets[BENCHMARK]

    histories = []

    for symbol in SECTORS:
        if symbol not in markets:
            continue

        history = analyze_sector(
            symbol,
            markets[symbol],
            benchmark,
        )

        histories.append(
            analyze_persistence(history)
        )

    combined = pd.concat(histories)

    for horizon in HORIZONS:
        print(
            f"\n===== {horizon}-DAY OUTCOMES =====\n"
        )

        summary = summarize_persistence(
            combined,
            horizon,
        )

        print(
            f"{'Phase':<12}"
            f"{'Samples':>9}"
            f"{'Same':>9}"
            f"{'Leading':>10}"
            f"{'Positive':>11}"
            f"{'Beat SPY':>11}"
            f"{'Avg Ret':>11}"
        )

        print("-" * 73)

        for _, row in summary.iterrows():
            print(
                f"{row['phase']:<12}"
                f"{int(row['samples']):>9}"
                f"{row['same_phase']:>8.1f}%"
                f"{row['leading']:>9.1f}%"
                f"{row['positive']:>10.1f}%"
                f"{row['beat_spy']:>10.1f}%"
                f"{row['average_return']:>+10.2f}%"
            )

    print("\nMomentum persistence analysis complete.")


if __name__ == "__main__":
    main()
