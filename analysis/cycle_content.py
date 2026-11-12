
from datetime import datetime, timezone

from database.prisma_client import (
    db,
    connect,
    disconnect,
)


def serialize_assessment(assessment):
    if assessment is None:
        return None

    return {
        "id": str(assessment.id),
        "cycle_type": assessment.cycle_type,
        "classification": assessment.classification,
        "confidence": (
            float(assessment.confidence)
            if assessment.confidence is not None
            else None
        ),
        "probabilities": assessment.probabilities,
        "summary": assessment.summary,
        "supporting_evidence": assessment.supporting_evidence,
        "assessed_at": (
            assessment.assessed_at.isoformat()
            if assessment.assessed_at
            else None
        ),
    }


async def get_latest_cycle(cycle_type):
    assessment = await db.cycle_assessments.find_first(
        where={
            "cycle_type": cycle_type,
        },
        order={
            "assessed_at": "desc",
        },
    )

    return serialize_assessment(assessment)


async def load_cycle_context():
    economic = await get_latest_cycle("economic")
    market = await get_latest_cycle("stock_market")

    return {
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "economic": economic,
        "stock_market": market,
    }


async def main():
    await connect()

    try:
        context = await load_cycle_context()

        print("\n===== LAYER 2 CYCLE CONTEXT =====\n")

        for name in ("economic", "stock_market"):
            assessment = context[name]

            print(f"{name.upper()}:")

            if assessment is None:
                print("  No assessment available.")
                continue

            print(
                "  Classification:",
                assessment["classification"],
            )

            print(
                "  Confidence:",
                assessment["confidence"],
            )

            print(
                "  Assessed at:",
                assessment["assessed_at"],
            )

            print(
                "  Summary:",
                assessment["summary"],
            )

            print()

    finally:
        await disconnect()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
