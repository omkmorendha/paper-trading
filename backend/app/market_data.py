import asyncio
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import NamedTuple

# range -> yfinance interval (validated live by scripts/spike_yfinance.py, R1/I1)
RANGE_INTERVAL = {
    "1d": "5m",
    "5d": "30m",
    "1mo": "1d",
    "6mo": "1d",
    "1y": "1d",
    "5y": "1wk",
}
HISTORY_RANGES = tuple(RANGE_INTERVAL)

_PRICE_4DP = Decimal("0.0001")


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


def _dec4(value: float | int) -> Decimal:
    """Float at the provider boundary -> Decimal price, 4 dp (spec: money rule D5)."""
    return Decimal(str(value)).quantize(_PRICE_4DP)


class YFinanceProvider(MarketDataProvider):
    """yfinance-backed provider. yfinance is synchronous, so every call runs in
    asyncio.to_thread. Error mapping established by the R1 spike (I1): unknown
    symbols surface as KeyError on fast_info / an empty history frame; anything
    else (network, rate limit, upstream breakage) maps to ProviderUnavailable."""

    async def get_quote(self, symbol: str) -> Quote:
        return await asyncio.to_thread(self._get_quote_sync, symbol)

    def _get_quote_sync(self, symbol: str) -> Quote:
        import yfinance as yf

        try:
            fast_info = yf.Ticker(symbol).fast_info
            last = fast_info["last_price"]
            prev = fast_info["previous_close"]
        except KeyError:
            raise SymbolNotFound(symbol) from None
        except Exception as e:
            raise ProviderUnavailable(str(e)) from e
        if last is None or prev is None:
            raise SymbolNotFound(symbol)
        return Quote(symbol=symbol.upper(), price=_dec4(last), prev_close=_dec4(prev))

    async def get_history(self, symbol: str, range_: str) -> list[OHLCBar]:
        return await asyncio.to_thread(self._get_history_sync, symbol, range_)

    def _get_history_sync(self, symbol: str, range_: str) -> list[OHLCBar]:
        import yfinance as yf

        interval = RANGE_INTERVAL[range_]  # router validates; KeyError here is a bug
        try:
            df = yf.Ticker(symbol).history(period=range_, interval=interval)
        except Exception as e:
            raise ProviderUnavailable(str(e)) from e
        # Dividend/split events appear as rows with NaN OHLC — not price bars.
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        if df.empty:
            raise SymbolNotFound(symbol)
        return [
            OHLCBar(
                timestamp=row.Index.tz_convert("UTC").to_pydatetime(),
                open=_dec4(row.Open),
                high=_dec4(row.High),
                low=_dec4(row.Low),
                close=_dec4(row.Close),
            )
            for row in df.itertuples()
        ]

    async def search(self, query: str) -> list[SymbolMatch]:
        return await asyncio.to_thread(self._search_sync, query)

    def _search_sync(self, query: str) -> list[SymbolMatch]:
        import yfinance as yf

        try:
            results = yf.Search(query, max_results=10).quotes
        except Exception as e:
            raise ProviderUnavailable(str(e)) from e
        matches = []
        for r in results:
            symbol = r.get("symbol")
            name = r.get("shortname") or r.get("longname")
            if symbol and name:
                matches.append(
                    SymbolMatch(symbol=symbol, name=name, exchange=r.get("exchange") or "")
                )
        return matches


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
