import os
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import get_session as get_db_session
from app.deps import get_provider, get_quote_cache
from app.main import app
from app.market_data import FakeProvider, OHLCBar, Quote, QuoteCache, SymbolMatch
from app.models import Account, Base

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://paper:paper@localhost:5432/paper_test"
)
SEED_CASH = Decimal("100000.00")

AAPL = Quote(symbol="AAPL", price=Decimal("201.4500"), prev_close=Decimal("199.2000"))
MSFT = Quote(symbol="MSFT", price=Decimal("420.0000"), prev_close=Decimal("425.0000"))

AAPL_BARS = [
    OHLCBar(
        timestamp=datetime(2026, 6, day, 13, 30, tzinfo=timezone.utc),
        open=Decimal("200.0000"),
        high=Decimal("203.0000"),
        low=Decimal("199.5000"),
        close=Decimal("201.4500"),
    )
    for day in (10, 11, 12)
]

MATCHES = [
    SymbolMatch(symbol="AAPL", name="Apple Inc.", exchange="NMS"),
    SymbolMatch(symbol="AMAT", name="Applied Materials, Inc.", exchange="NMS"),
]


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider(
        quotes={"AAPL": AAPL, "MSFT": MSFT},
        history={"AAPL": AAPL_BARS},
        matches=MATCHES,
    )


@pytest.fixture
def quote_cache() -> QuoteCache:
    return QuoteCache(ttl_seconds=60)


async def _ensure_test_database() -> None:
    """Create the paper_test database on the local Postgres if missing."""
    admin = create_async_engine(
        TEST_DATABASE_URL.rsplit("/", 1)[0] + "/paper",
        isolation_level="AUTOCOMMIT",
    )
    async with admin.connect() as conn:
        exists = await conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = 'paper_test'")
        )
        if exists.scalar() is None:
            await conn.execute(text("CREATE DATABASE paper_test"))
    await admin.dispose()


@pytest.fixture
async def db_engine():
    await _ensure_test_database()
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text('TRUNCATE "transaction", position, account RESTART IDENTITY CASCADE')
        )
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return async_sessionmaker(db_engine, expire_on_commit=False)


@pytest.fixture
async def db_session(session_factory):
    async with session_factory() as session:
        yield session


@pytest.fixture
async def seeded_account(db_session) -> Account:
    async with db_session.begin():
        account = Account(cash_balance=SEED_CASH)
        db_session.add(account)
    return account


@pytest.fixture
async def client(fake_provider, quote_cache):
    app.dependency_overrides[get_provider] = lambda: fake_provider
    app.dependency_overrides[get_quote_cache] = lambda: quote_cache
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def db_client(fake_provider, quote_cache, session_factory, seeded_account):
    """Client wired to the test database (and a seeded account) for routes
    that hit Postgres."""

    async def _test_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_provider] = lambda: fake_provider
    app.dependency_overrides[get_quote_cache] = lambda: quote_cache
    app.dependency_overrides[get_db_session] = _test_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
