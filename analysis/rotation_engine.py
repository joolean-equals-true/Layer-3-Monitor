
import asyncio
import json
from datetime import date, datetime, timezone

from analysis.relative_strength import rank_sectors
from analysis.sector_classifier import classify_sectors
from analysis.cycle_content import load_cycle_context
from database.prisma_client import connect, disconnect

from analysis.indicators import load_sector_indicators
from analysis.sector_evidence import (
    get_historical_evidence,
    get_seasonality_evidence,
)
from database.sector_repository import (
    save_sector_assessments,
)
from data.sector_data import BENCHMARK


def assess_sector(strength, rotation, cycles):
    symbol = strength["symbol"]

    phase = rotation["rotation_phase"]
    rs_5d = float(rotation["rs_5d"])
    rs_20d = float(rotation["rs_20d"])
    momentum = float(rotation["relative_momentum"])

    rs_60d = strength.get("rs_60d")
    sector_return_20d = strength.get("return_20d")
    sector_return_60d = strength.get("return_60d")

    economic = cycles.get("economic") or {}
    market = cycles.get("stock_market") or {}

    economic_phase = economic.get("classification")
    market_phase = market.get("classification")

    supporting = []
    conflicting = []

    # These are transparent research heuristics,
    # not calibrated probabilities or trade signals.
    score = 0

    if phase == "leading":
        score += 2
        supporting.append(
            "Sector is currently in the leading rotation phase."
        )
    elif phase == "improving":
        score += 1
        supporting.append(
            "Sector relative momentum is improving."
        )
    elif phase == "weakening":
        conflicting.append(
            "Sector leadership is weakening."
        )
    elif phase == "lagging":
        score -= 2
        conflicting.append(
            "Sector is currently lagging the benchmark."
        )

    if rs_20d > 0:
        score += 1
        supporting.append(
            f"Sector outperformed SPY over 20 sessions "
            f"by {rs_20d:+.2f} percentage points."
        )
    elif rs_20d < 0:
        score -= 1
        conflicting.append(
            f"Sector underperformed SPY over 20 sessions "
            f"by {abs(rs_20d):.2f} percentage points."
        )

    if rs_5d > 0:
        supporting.append(
            "Recent 5-session relative performance is positive."
        )
    elif rs_5d < 0:
        conflicting.append(
            "Recent 5-session relative performance is negative."
        )

    if momentum > 0:
        supporting.append(
            "Smoothed relative momentum is positive."
        )
    elif momentum < 0:
        conflicting.append(
            "Smoothed relative momentum is negative."
        )

    # Layer 2 supplies market-wide context.
    # Do not assume expansion benefits every sector
    # or that a mixed market favors a specific sector.
    context = {
        "economic_cycle": economic_phase,
        "economic_confidence": economic.get("confidence"),
        "economic_summary": economic.get("summary"),
        "economic_assessed_at": economic.get("assessed_at"),
        "stock_market_cycle": market_phase,
        "market_confidence": market.get("confidence"),
        "market_summary": market.get("summary"),
        "market_assessed_at": market.get("assessed_at"),
    }

    if economic_phase is None:
        conflicting.append(
            "Economic cycle assessment is unavailable."
        )

    if market_phase is None:
        conflicting.append(
            "Stock market cycle assessment is unavailable."
        )
    elif market_phase == "mixed":
        conflicting.append(
            "Broad stock market conditions are mixed."
        )

    if score >= 2:
        priority = "favorable"
    elif score <= -2:
        priority = "unfavorable"
    else:
        priority = "neutral"

    return {
        "symbol": symbol,
        "sector": strength["sector"],
        "research_priority": priority,
        "research_score": score,
        "rotation_phase": phase,
        "rs_5d": rs_5d,
        "rs_20d": rs_20d,
        "rs_60d": rs_60d,
        "relative_momentum": momentum,
        "return_20d": sector_return_20d,
        "return_60d": sector_return_60d,
        "cycle_context": context,
        "supporting_evidence": supporting,
        "conflicting_evidence": conflicting,
        "historical_evidence": None,
        "seasonality_evidence": None,
        "assessment_status": "preliminary",
    }



async def build_rotation_assessments():
    cycles = await load_cycle_context()

    strengths = rank_sectors()
    rotations = classify_sectors()

    markets = load_sector_indicators()
    benchmark = markets[BENCHMARK]

    # Use the last completed market-data session,
    # not the computer's current calendar date.
    assessment_date = benchmark.index[-1].date()

    rotation_lookup = {
        item["symbol"]: item
        for item in rotations
    }

    assessments = []

    for strength in strengths:
        symbol = strength["symbol"]

        rotation = rotation_lookup.get(symbol)

        if rotation is None or symbol not in markets:
            continue

        assessment = assess_sector(
            strength,
            rotation,
            cycles,
        )

        historical = get_historical_evidence(
            symbol,
            markets[symbol],
            benchmark,
            rotation["rotation_phase"],
        )

        seasonal = get_seasonality_evidence(
            markets[symbol],
            benchmark,
            assessment_date,
        )

        assessment["historical_evidence"] = historical
        assessment["seasonality_evidence"] = seasonal

        # Historical findings are evidence, not
        # independently validated forecast signals.
        # Preserve the original preliminary score.
        assessment["assessment_status"] = (
            "evidence_integrated"
        )

        assessments.append(assessment)

    assessments.sort(
        key=lambda item: (
            item["research_score"],
            item["rs_20d"],
        ),
        reverse=True,
    )

    return {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "assessment_date": assessment_date.isoformat(),
        "cycle_context": cycles,
        "assessments": assessments,
    }

async def main():
    await connect()

    try:
        result = await build_rotation_assessments()

        saved = await save_sector_assessments(
            result["assessments"],
            date.fromisoformat(result["assessment_date"]),
        )

        print(f"\nSaved {len(saved)} sector assessments to Supabase.")

        cycles = result["cycle_context"]

        economic = cycles.get("economic") or {}
        market = cycles.get("stock_market") or {}

        print("\n===== SECTOR ROTATION ENGINE =====\n")

        print(
            "Economic cycle:",
            economic.get("classification"),
        )

        print(
            "Stock market cycle:",
            market.get("classification"),
        )

        print("\n===== SECTOR RESEARCH PRIORITIES =====\n")

        print(
            f"{'ETF':<7}"
            f"{'Sector':<24}"
            f"{'Phase':<12}"
            f"{'RS 20D':>10}"
            f"{'Score':>8}"
            f"{'Priority':>15}"
        )

        print("-" * 76)

        for item in result["assessments"]:
            print(
                f"{item['symbol']:<7}"
                f"{item['sector'][:23]:<24}"
                f"{item['rotation_phase']:<12}"
                f"{item['rs_20d']:>+9.2f}%"
                f"{item['research_score']:>8}"
                f"{item['research_priority']:>15}"
            )

        print("\n===== FAVORABLE SECTOR EVIDENCE =====")

        for item in result["assessments"]:
            if item["research_priority"] != "favorable":
                continue

            print(
                f"\n{item['symbol']} — {item['sector']}"
            )

            print("Supporting:")
            for evidence in item["supporting_evidence"]:
                print(f"  + {evidence}")

            print("Conflicting:")
            for evidence in item["conflicting_evidence"]:
                print(f"  - {evidence}")

        print(
            f"\nAssessment date: {result['assessment_date']} "
            "(last completed session)."
        )

        print(
            "Note: Scores are transparent research heuristics "
            "(rotation phase + 20-day relative strength). "
            "Historical and seasonal evidence is attached to each "
            "sector as descriptive context, not as a forecast."
        )

        # Temporary local output for inspection.
        # Database persistence comes after validation.
        with open(
            "rotation_assessments.json",
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                result,
                file,
                indent=2,
                default=str,
            )

        print(
            "\nSaved rotation_assessments.json"
        )

    finally:
        await disconnect()


if __name__ == "__main__":
    asyncio.run(main())
