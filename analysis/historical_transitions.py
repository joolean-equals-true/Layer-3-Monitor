
import pandas as pd

from data.sector_data import (
    SECTORS,
    BENCHMARK,
)

from analysis.indicators import (
    load_sector_indicators,
)


HORIZONS = (5, 10, 20, 30)


def classify_phase(rs20, rs5):
    momentum = (rs5 / 5) - (rs20 / 20)

    if rs20 >= 0 and momentum >= 0:
        return "leading"

    if rs20 >= 0 and momentum < 0:
        return "weakening"

    if rs20 < 0 and momentum >= 0:
        return "improving"

    return "lagging"


def analyze_sector(symbol, sector, benchmark):
    # Align both price series by trading session.
    prices = pd.concat(
        [
            sector["close"].rename("sector"),
            benchmark["close"].rename("spy"),
        ],
        axis=1,
        join="inner",
    ).dropna().sort_index()

    if len(prices) < 61:
        return pd.DataFrame()

    # Relative strength over historical periods.
    for period in (5, 20):
        sector_return = (
            prices["sector"].pct_change(period)
            * 100
        )

        spy_return = (
            prices["spy"].pct_change(period)
            * 100
        )

        prices[f"rs_{period}d"] = (
            sector_return - spy_return
        )

    prices["relative_momentum"] = (
        prices["rs_5d"] / 5
        - prices["rs_20d"] / 20
    )
    
    # Smooth relative momentum across five sessions.
    prices["smoothed_momentum"] = (
        prices["relative_momentum"]
        .rolling(5, min_periods=5)
        .mean()
    )

    # Historical rotation classifications.
    prices["phase"] = prices.apply(
        lambda row: (
            "leading"
            if row["rs_20d"] >= 0
            and row["smoothed_momentum"] >= 0
            else "weakening"
            if row["rs_20d"] >= 0
            else "improving"
            if row["smoothed_momentum"] >= 0
            else "lagging"
        )
        if pd.notna(row["rs_20d"])
        and pd.notna(row["smoothed_momentum"])
        else None,
        axis=1,
    )

    # Subsequent returns, measured only
    # after the historical signal date.
    for horizon in HORIZONS:
        prices[f"future_return_{horizon}d"] = (
            prices["sector"].shift(-horizon)
            / prices["sector"]
            - 1
        ) * 100

        prices[f"future_spy_{horizon}d"] = (
            prices["spy"].shift(-horizon)
            / prices["spy"]
            - 1
        ) * 100

        prices[f"future_excess_{horizon}d"] = (
            prices[f"future_return_{horizon}d"]
            - prices[f"future_spy_{horizon}d"]
        )

    prices["symbol"] = symbol

    # Track the age of each rotation phase.
    changes = prices["phase"].ne(
        prices["phase"].shift()
    )

    groups = changes.cumsum()

    prices["phase_age"] = (
        prices.groupby(groups).cumcount() + 1
    )

    return prices.dropna(
        subset=["phase"]
    )


def summarize_transitions(history):
    results = []

    for phase in (
        "leading",
        "weakening",
        "improving",
        "lagging",
    ):
        subset = history[
            history["phase"] == phase
        ]

        if subset.empty:
            continue

        summary = {
            "phase": phase,
            "observations": len(subset),
        }

        for horizon in HORIZONS:
            future = subset.dropna(
                subset=[
                    f"future_return_{horizon}d",
                    f"future_excess_{horizon}d",
                ]
            )

            if future.empty:
                continue

            summary[f"avg_{horizon}d"] = (
                future[
                    f"future_return_{horizon}d"
                ].mean()
            )

            summary[f"win_rate_{horizon}d"] = (
                future[
                    f"future_return_{horizon}d"
                ].gt(0).mean() * 100
            )

            summary[f"outperform_{horizon}d"] = (
                future[
                    f"future_excess_{horizon}d"
                ].gt(0).mean() * 100
            )

        results.append(summary)

    return results



def analyze_phase_events(history):
    """
    Analyze each phase entry as one event.

    Avoid treating every consecutive day in the
    same phase as a separate entry event.
    """

    history = history.sort_index().copy()

    history["new_phase"] = (
        history["phase"]
        != history["phase"].shift(1)
    )

    history["event_id"] = (
        history["new_phase"].cumsum()
    )

    events = []

    for event_id, group in history.groupby(
        "event_id"
    ):
        first = group.iloc[0]
        last = group.iloc[-1]

        start_position = history.index.get_loc(
            group.index[0]
        )

        end_position = history.index.get_loc(
            group.index[-1]
        )

        event = {
            "symbol": first["symbol"],
            "phase": first["phase"],
            "start_date": group.index[0],
            "duration": len(group),
            "next_phase": None,
        }

        if end_position + 1 < len(history):
            event["next_phase"] = (
                history.iloc[end_position + 1]["phase"]
            )

        # Forward returns from the beginning
        # of the phase, not from its end.
        for horizon in HORIZONS:
            target = start_position + horizon

            if target >= len(history):
                event[f"return_{horizon}d"] = None
                event[f"excess_{horizon}d"] = None
                continue

            start_price = history.iloc[
                start_position
            ]["sector"]

            end_price = history.iloc[
                target
            ]["sector"]

            start_spy = history.iloc[
                start_position
            ]["spy"]

            end_spy = history.iloc[
                target
            ]["spy"]

            sector_return = (
                end_price / start_price - 1
            ) * 100

            spy_return = (
                end_spy / start_spy - 1
            ) * 100

            event[f"return_{horizon}d"] = (
                sector_return
            )

            event[f"excess_{horizon}d"] = (
                sector_return - spy_return
            )

        events.append(event)

    return pd.DataFrame(events)



def summarize_phase_events(events):
    print("\n===== PHASE ENTRY STATISTICS =====\n")

    horizons = (10, 20, 30)

    header = (
        f"{'Phase':<12}"
        f"{'Events':>8}"
        f"{'Median Days':>14}"
    )

    for horizon in horizons:
        header += f"{f'Avg {horizon}D':>12}"

    for horizon in horizons:
        header += f"{f'Beat {horizon}D':>12}"

    print(header)
    print("-" * len(header))

    for phase in (
        "leading",
        "weakening",
        "improving",
        "lagging",
    ):
        subset = events[events["phase"] == phase]

        if subset.empty:
            continue

        # Exclude unfinished final phases when
        # calculating completed phase duration.
        durations = subset[
            subset["next_phase"].notna()
        ]["duration"]

        median_days = (
            durations.median()
            if not durations.empty
            else float("nan")
        )

        row = (
            f"{phase:<12}"
            f"{len(subset):>8}"
            f"{median_days:>14.1f}"
        )

        for horizon in horizons:
            return_col = f"return_{horizon}d"
            excess_col = f"excess_{horizon}d"

            completed = subset.dropna(
                subset=[return_col, excess_col]
            )

            avg_return = completed[return_col].mean()
            row += f"{avg_return:>+11.2f}%"

        for horizon in horizons:
            return_col = f"return_{horizon}d"
            excess_col = f"excess_{horizon}d"

            completed = subset.dropna(
                subset=[return_col, excess_col]
            )

            beat_spy = (
                completed[excess_col].gt(0).mean() * 100
                if not completed.empty
                else float("nan")
            )

            row += f"{beat_spy:>11.1f}%"

        print(row)


def summarize_transition_matrix(events):
    print(
        "\n===== PHASE TRANSITION PROBABILITIES =====\n"
    )

    completed = events.dropna(
        subset=["next_phase"]
    )

    matrix = pd.crosstab(
        completed["phase"],
        completed["next_phase"],
        normalize="index",
    ) * 100

    order = [
        "leading",
        "weakening",
        "improving",
        "lagging",
    ]

    matrix = matrix.reindex(
        index=order,
        columns=order,
        fill_value=0,
    )

    print(matrix.round(1).to_string())

    print(
        "\nPercentages describe the next phase "
        "after the current phase ends."
    )


def main():
    print(
        "\n===== HISTORICAL SECTOR TRANSITIONS =====\n"
    )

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

        if not history.empty:
            histories.append(history)

    if not histories:
        print("No historical data available.")
        return

    combined = pd.concat(histories)
    
    all_events = []

    for history in histories:
        events = analyze_phase_events(history)

        if not events.empty:
            all_events.append(events)

    if all_events:
        combined_events = pd.concat(
            all_events,
            ignore_index=True,
        )

    summarize_phase_events(combined_events)

    summarize_transition_matrix(
        combined_events
    )

    print(
        f"Historical sector observations: "
        f"{len(combined):,}\n"
    )

  
    summaries = summarize_transitions(combined)

    print("\n===== HISTORICAL PHASE PERFORMANCE =====\n")

    horizons = (10, 20, 30)

    header = (
        f"{'Phase':<12}"
        f"{'Count':>8}"
    )

    for horizon in horizons:
        header += f"{f'Avg {horizon}D':>12}"

    for horizon in horizons:
        header += f"{f'Beat {horizon}D':>12}"

    print(header)
    print("-" * len(header))

    for item in summaries:
        row = (
            f"{item['phase']:<12}"
            f"{item['observations']:>8}"
        )

        for horizon in horizons:
            value = item.get(
                f"avg_{horizon}d",
                float("nan"),
            )
            row += f"{value:>+11.2f}%"

        for horizon in horizons:
            value = item.get(
                f"outperform_{horizon}d",
                float("nan"),
            )
            row += f"{value:>11.1f}%"

        print(row)

    print(
        "\nHistorical transition analysis complete."
    )


    print(
        f"{'Phase':<12}"
        f"{'Count':>8}"
        f"{'Avg 10D':>12}"
        f"{'Win 10D':>12}"
        f"{'Beat SPY':>12}"
    )

    print("-" * 56)

    for item in summaries:
        print(
            f"{item['phase']:<12}"
            f"{item['observations']:>8}"
            f"{item.get('avg_10d', 0):>+11.2f}%"
            f"{item.get('win_rate_10d', 0):>11.1f}%"
            f"{item.get('outperform_10d', 0):>11.1f}%"
        )

    print(
        "\nHistorical transition analysis complete."
    )


if __name__ == "__main__":
    main()
