import json
from datetime import datetime, time, timezone

from prisma import Json

from database.prisma_client import db


def to_json(value):
    """Wrap a value for a Prisma Json column.

    The json round trip converts numpy floats, Timestamps, dates, etc.
    into plain JSON-safe types.
    """
    if value is None:
        return None
    return Json(json.loads(json.dumps(value, default=str)))


def make_database_record(assessment, assessment_date):
    return {
        "symbol": assessment["symbol"],
        "sector": assessment["sector"],
        "assessment_date": datetime.combine(
            assessment_date,
            time.min,
            tzinfo=timezone.utc,
        ),
        "research_priority": assessment["research_priority"],
        "research_score": assessment["research_score"],
        "rotation_phase": assessment["rotation_phase"],
        "rs_5d": assessment["rs_5d"],
        "rs_20d": assessment["rs_20d"],
        "rs_60d": assessment["rs_60d"],
        "relative_momentum": assessment["relative_momentum"],
        "return_20d": assessment["return_20d"],
        "return_60d": assessment["return_60d"],
        "economic_cycle": (
            assessment["cycle_context"]["economic_cycle"]
        ),
        "market_cycle": (
            assessment["cycle_context"]["stock_market_cycle"]
        ),
        "cycle_context": to_json(assessment["cycle_context"]),
        "historical_evidence": to_json(
            assessment["historical_evidence"]
        ),
        "seasonality_evidence": to_json(
            assessment["seasonality_evidence"]
        ),
        "supporting_evidence": to_json(
            assessment["supporting_evidence"]
        ),
        "conflicting_evidence": to_json(
            assessment["conflicting_evidence"]
        ),
        "assessment_status": assessment["assessment_status"],
    }
async def save_sector_assessments(
    assessments,
    assessment_date,
):
    saved = []

    for assessment in assessments:
        record = make_database_record(
            assessment, assessment_date
        )

        result = await db.sector_rotation.upsert(
            where={
                "symbol_assessment_date": {
                    "symbol": record["symbol"],
                    "assessment_date": record["assessment_date"],
                }
            },
            data={
                "create": record,
                "update": {
                    key: value
                    for key, value in record.items()
                    if key not in (
                        "symbol",
                        "assessment_date",
                    )
                },
            },
        )

        saved.append(result)

    return saved

async def get_latest_sector_assessments():
    latest = await db.sector_rotation.find_first(
        order={"assessment_date": "desc"}
    )

    if latest is None:
        return []

    return await db.sector_rotation.find_many(
        where={
            "assessment_date": latest.assessment_date
        },
        order=[
            {"research_score": "desc"},
            {"rs_20d": "desc"},
        ],
    )