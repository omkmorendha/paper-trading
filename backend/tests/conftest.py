from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.deps import get_provider, get_quote_cache
from app.main import app
from app.market_data import FakeProvider, OHLCBar, Quote, QuoteCache, SymbolMatch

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


@pytest.fixture
async def client(fake_provider, quote_cache):
    app.dependency_overrides[get_provider] = lambda: fake_provider
    app.dependency_overrides[get_quote_cache] = lambda: quote_cache
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
