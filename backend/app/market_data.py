from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import NamedTuple

HISTORY_RANGES = ("1d", "5d", "1mo", "6mo", "1y", "5y")


class SymbolNotFound(Exception):
    """The provider does not recognize the symbol."""


class ProviderUnavailable(Exception):
    """Network failure, rate limit, or upstream breakage."""


class Quote(NamedTuple):
    symbol: str
    price: Decimal
    prev_close: Decimal


class OHLCBar(NamedTuple):
    timestamp: datetime  # bar open time, UTC
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


class SymbolMatch(NamedTuple):
    symbol: str  # "AAPL" — fills the order form on select
    name: str  # "Apple Inc." — shown in the typeahead row
    exchange: str  # "NMS" — display only


class MarketDataProvider(ABC):
    @abstractmethod
    async def get_quote(self, symbol: str) -> Quote:
        """Raise SymbolNotFound for unknown symbols,
        ProviderUnavailable for network/rate-limit failures."""

    @abstractmethod
    async def get_history(self, symbol: str, range_: str) -> list[OHLCBar]:
        """OHLC bars for a range in HISTORY_RANGES. Same exceptions."""

    @abstractmethod
    async def search(self, query: str) -> list[SymbolMatch]:
        """Symbol/name lookup for typeahead. Same exceptions."""


@dataclass
class CachedQuote:
    symbol: str
    price: Decimal
    prev_close: Decimal
    fetched_at: datetime  # UTC


class QuoteCache:
    """Process-local quote cache. Expired entries are deliberately retained
    (never evicted) so reads can serve them with stale=True during provider
    outages — see spec Key flows: outage degradation."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._entries: dict[str, CachedQuote] = {}

    def get(self, symbol: str) -> CachedQuote | None:
        """Return the entry even if expired; None only if never cached."""
        return self._entries.get(symbol.upper())

    def get_fresh(self, symbol: str) -> CachedQuote | None:
        entry = self.get(symbol)
        if entry is None:
            return None
        if datetime.now(timezone.utc) - entry.fetched_at > self._ttl:
            return None
        return entry

    def put(self, quote: Quote, fetched_at: datetime | None = None) -> CachedQuote:
        entry = CachedQuote(
            symbol=quote.symbol.upper(),
            price=quote.price,
            prev_close=quote.prev_close,
            fetched_at=fetched_at or datetime.now(timezone.utc),
        )
        self._entries[entry.symbol] = entry
        return entry


class FakeProvider(MarketDataProvider):
    """In-memory provider for tests. Set .fail = True to simulate an outage."""

    def __init__(
        self,
        quotes: dict[str, Quote] | None = None,
        history: dict[str, list[OHLCBar]] | None = None,
        matches: list[SymbolMatch] | None = None,
    ) -> None:
        self.quotes = quotes or {}
        self.history = history or {}
        self.matches = matches or []
        self.fail = False
        self.call_counts: dict[str, int] = defaultdict(int)

    async def get_quote(self, symbol: str) -> Quote:
        self.call_counts["get_quote"] += 1
        if self.fail:
            raise ProviderUnavailable("fake outage")
        try:
            return self.quotes[symbol.upper()]
        except KeyError:
            raise SymbolNotFound(symbol) from None

    async def get_history(self, symbol: str, range_: str) -> list[OHLCBar]:
        self.call_counts["get_history"] += 1
        if self.fail:
            raise ProviderUnavailable("fake outage")
        try:
            return self.history[symbol.upper()]
        except KeyError:
            raise SymbolNotFound(symbol) from None

    async def search(self, query: str) -> list[SymbolMatch]:
        self.call_counts["search"] += 1
        if self.fail:
            raise ProviderUnavailable("fake outage")
        q = query.lower()
        return [
            m
            for m in self.matches
            if q in m.symbol.lower() or q in m.name.lower()
        ]
