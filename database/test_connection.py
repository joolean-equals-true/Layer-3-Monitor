
import asyncio

from database.prisma_client import db, connect, disconnect


async def main():
    await connect()

    try:
        print("\nConnected to Supabase successfully!")

        records = await db.sector_rotation.find_many()

        print(f"Sector rotation records: {len(records)}")

        for record in records:
            print(
                record.symbol,
                record.sector,
                record.research_priority,
            )

        print("\nSector rotation table accessible!")

    finally:
        await disconnect()


if __name__ == "__main__":
    asyncio.run(main())
