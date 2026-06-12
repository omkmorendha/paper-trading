from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.market_data import (
    FakeProvider,
    ProviderUnavailable,
    Quote,
    QuoteCache,
    SymbolNotFound,
)

AAPL = Quote(symbol="AAPL", price=Decimal("201.4500"), prev_close=Decimal("199.2000"))


def test_get_fresh_within_ttl():
    cache = QuoteCache(ttl_seconds=60)
    cache.put(AAPL)
    entry = cache.get_fresh("AAPL")
    assert entry is not None
    assert entry.price == Decimal("201.4500")


def test_get_fresh_expired_returns_none_but_get_retains_entry():
    cache = QuoteCache(ttl_seconds=60)
    old = datetime.now(timezone.utc) - timedelta(seconds=61)
    cache.put(AAPL, fetched_at=old)
    assert cache.get_fresh("AAPL") is None
    stale = cache.get("AAPL")
    assert stale is not None  # retained for stale-serving during outages
    assert stale.fetched_at == old


def test_get_unknown_symbol_returns_none():
    cache = QuoteCache(ttl_seconds=60)
    assert cache.get("MSFT") is None
    assert cache.get_fresh("MSFT") is None


def test_symbol_lookup_is_case_insensitive():
    cache = QuoteCache(ttl_seconds=60)
    cache.put(AAPL)
    assert cache.get_fresh("aapl") is not None


def test_put_overwrites_existing_entry():
    cache = QuoteCache(ttl_seconds=60)
    old = datetime.now(timezone.utc) - timedelta(seconds=120)
    cache.put(AAPL, fetched_at=old)
    cache.put(Quote("AAPL", Decimal("202.0000"), Decimal("199.2000")))
    entry = cache.get_fresh("AAPL")
    assert entry is not None
    assert entry.price == Decimal("202.0000")


async def test_fake_provider_quote_and_not_found():
    fake = FakeProvider(quotes={"AAPL": AAPL})
    assert (await fake.get_quote("aapl")).price == Decimal("201.4500")
    with pytest.raises(SymbolNotFound):
        await fake.get_quote("ZZZZ")
    assert fake.call_counts["get_quote"] == 2


async def test_fake_provider_outage():
    fake = FakeProvider(quotes={"AAPL": AAPL})
    fake.fail = True
    with pytest.raises(ProviderUnavailable):
        await fake.get_quote("AAPL")
