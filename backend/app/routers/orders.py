from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import get_provider, get_quote_cache
from app.market_data import (
    MarketDataProvider,
    ProviderUnavailable,
    QuoteCache,
    SymbolNotFound,
)
from app.routers.quotes import normalize_symbol
from app.schemas import OrderRequest, TransactionResponse
from app.services.orders import execute_order

router = APIRouter()


async def _fresh_price(
    symbol: str, provider: MarketDataProvider, cache: QuoteCache
) -> Decimal:
    """Orders never fill stale (spec D1): a cache entry within TTL or a
    successful live fetch — otherwise 503 and the order is not placed."""
    entry = cache.get_fresh(symbol)
    if entry is not None:
        return entry.price
    try:
        quote = await provider.get_quote(symbol)
    except SymbolNotFound:
        raise HTTPException(status_code=422, detail=f"unknown symbol: {symbol}")
    except ProviderUnavailable:
        raise HTTPException(
            status_code=503, detail="market data unavailable, order not placed"
        )
    return cache.put(quote).price


@router.post("/orders", status_code=201)
async def place_order(
    order: OrderRequest,
    provider: MarketDataProvider = Depends(get_provider),
    cache: QuoteCache = Depends(get_quote_cache),
    session: AsyncSession = Depends(get_session),
) -> TransactionResponse:
    try:
        symbol = normalize_symbol(order.symbol)
    except SymbolNotFound:
        raise HTTPException(status_code=422, detail=f"unknown symbol: {order.symbol}")
    price = await _fresh_price(symbol, provider, cache)
    txn = await execute_order(session, symbol, order.side, order.quantity, price)
    return TransactionResponse.model_validate(txn)
