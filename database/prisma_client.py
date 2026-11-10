from prisma import Prisma

db = Prisma()


async def connect():
    if not db.is_connected():
        await db.connect()
        print("Connected to database successfully!")


async def disconnect():
    if db.is_connected():
        await db.disconnect()
        print("Disconnected from database.")