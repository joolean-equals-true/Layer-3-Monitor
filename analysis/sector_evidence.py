
import math
import pandas as pd

from analysis.historical_transitions import (
    analyze_sector,
    summarize_transitions,
    analyze_phase_events,
)
from analysis.seasonality import (
    analyze_seasonality,
    summarize_seasonality,
)

HORIZONS = (10, 20, 30)

def safe_number(value):
    if value is None or pd.isna(value):
        return None

    value = float(value)
    return value if math.isfinite(value) else None

def get_historical_evidence(
    symbol,
    sector,
    benchmark,
    current_phase,
):
    history = analyze_sector(
        symbol, sector, benchmark
    )

    if history.empty:
        return {"status": "insufficient_data"}

    summaries = summarize_transitions(history)

    selected = next(
        (
            item for item in summaries
            if item["phase"] == current_phase
        ),
        None,
    )

    if selected is None:
        return {"status": "insufficient_data"}

    events = analyze_phase_events(history)

    phase_events = events[
        events["phase"] == current_phase
    ]

    horizons = {}

    for horizon in HORIZONS:
        return_col = f"future_return_{horizon}d"
        excess_col = f"future_excess_{horizon}d"

        observations = history[
            history["phase"] == current_phase
        ].dropna(subset=[return_col, excess_col])

        horizons[f"{horizon}d"] = {
            "samples": len(observations),
            "average_return": safe_number(
                selected.get(f"avg_{horizon}d")
            ),
            "positive_rate": safe_number(
                selected.get(f"win_rate_{horizon}d")
            ),
            "beat_spy_rate": safe_number(
                selected.get(f"outperform_{horizon}d")
            ),
            "average_excess": safe_number(
                observations[excess_col].mean()
            ),
            "median_return": safe_number(
                observations[return_col].median()
            ),
        }

    return {
        "status": "available",
        "phase": current_phase,
        "phase_observations": int(
            selected["observations"]
        ),
        "phase_entry_events": len(phase_events),
        "horizons": horizons,
        "method": "historical_daily_observations",
        "limitations": [
            "Forward return windows overlap.",
            "Historical observations are not independent.",
            "Results are descriptive, not predictive probabilities.",
        ],
    }

def get_seasonality_evidence(
    sector,
    benchmark,
    assessment_date,
):
    monthly = analyze_seasonality(
        sector, benchmark
    )

    month = assessment_date.month

    horizons = {}

    for horizon in HORIZONS:
        summary = summarize_seasonality(
            monthly,
            horizon=horizon,
        )

        selected = summary[
            summary["month"] == month
        ]

        if selected.empty:
            continue

        row = selected.iloc[0]

        horizons[f"{horizon}d"] = {
            "samples": int(row["samples"]),
            "average_return": safe_number(
                row["average_return"]
            ),
            "median_return": safe_number(
                row["median_return"]
            ),
            "positive_rate": safe_number(
                row["positive_rate"]
            ),
            "beat_spy_rate": safe_number(
                row["beat_spy_rate"]
            ),
            "average_excess": safe_number(
                row["average_excess"]
            ),
        }

    return {
        "status": (
            "available" if horizons
            else "insufficient_data"
        ),
        "calendar_month": month,
        "horizons": horizons,
        "method": "first_trading_day_of_month",
        "limitations": [
            "Historical samples start on the first trading day.",
            "Midmonth assessments are not directly comparable.",
            "Small samples and multiple comparisons limit reliability.",
        ],
    }