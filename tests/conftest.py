import pytest_asyncio

from app.database import Database


@pytest_asyncio.fixture
async def db():
    """A fresh in-memory database for each test."""
    database = Database(":memory:")
    await database.connect()
    yield database
    await database.close()
