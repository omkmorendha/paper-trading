from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_provider, get_quote_cache
from app.market_data import (
    HISTORY_RANGES,
    CachedQuote,
    MarketDataProvider,
    ProviderUnavailable,
    QuoteCache,
    SymbolNotFound,
)
from app.schemas import SYMBOL_RE, OHLCBarResponse, QuoteResponse

router = APIRouter()

_PCT_2DP = Decimal("0.01")
_PRICE_4DP = Decimal("0.0001")


def normalize_symbol(symbol: str) -> str:
    symbol = symbol.upper()
    if not SYMBOL_RE.match(symbol):
        raise SymbolNotFound(symbol)
    return symbol


def _to_response(entry: CachedQuote, stale: bool) -> QuoteResponse:
    change = (entry.price - entry.prev_close).quantize(_PRICE_4DP)
    change_pct = (
        (change / entry.prev_close * 100).quantize(_PCT_2DP)
        if entry.prev_close
        else Decimal("0.00")
    )
    return QuoteResponse(
        symbol=entry.symbol,
        price=entry.price,
        prev_close=entry.prev_close,
        change=change,
        change_pct=change_pct,
        stale=stale,
        fetched_at=entry.fetched_at,
    )


async def current_quote(
    symbol: str, provider: MarketDataProvider, cache: QuoteCache
) -> tuple[CachedQuote, bool]:
    """Cache-first quote with stale-serve fallback (spec: Key flows — quote
    serving & outage). Returns (entry, stale). Raises SymbolNotFound or, when
    the provider is down and nothing is cached, ProviderUnavailable."""
    entry = cache.get_fresh(symbol)
    if entry is not None:
        return entry, False
    try:
        quote = await provider.get_quote(symbol)
    except ProviderUnavailable:
        expired = cache.get(symbol)
        if expired is None:
            raise
        return expired, True
    return cache.put(quote), False


@router.get("/quotes/{symbol}")
async def get_quote(
    symbol: str,
    provider: MarketDataProvider = Depends(get_provider),
    cache: QuoteCache = Depends(get_quote_cache),
) -> QuoteResponse:
    entry, stale = await current_quote(normalize_symbol(symbol), provider, cache)
    return _to_response(entry, stale)


@router.get("/quotes/{symbol}/history")
async def get_history(
    symbol: str,
    range: str = "1mo",
    provider: MarketDataProvider = Depends(get_provider),
) -> list[OHLCBarResponse]:
    if range not in HISTORY_RANGES:
        raise HTTPException(
            status_code=422,
            detail=f"invalid range {range!r}; expected one of {', '.join(HISTORY_RANGES)}",
        )
    bars = await provider.get_history(normalize_symbol(symbol), range)
    return [OHLCBarResponse(**bar._asdict()) for bar in bars]
