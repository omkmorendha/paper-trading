from app.config import get_settings
from app.market_data import MarketDataProvider, QuoteCache, YFinanceProvider

_provider: MarketDataProvider = YFinanceProvider()
_cache = QuoteCache(ttl_seconds=get_settings().quote_cache_ttl_seconds)


def get_provider() -> MarketDataProvider:
    """FastAPI dependency; tests override with FakeProvider."""
    return _provider


def get_quote_cache() -> QuoteCache:
    """FastAPI dependency; tests override with a fresh cache."""
    return _cache
