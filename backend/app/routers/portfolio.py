from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import get_provider, get_quote_cache
from app.market_data import MarketDataProvider, QuoteCache
from app.models import Account, Position
from app.routers.quotes import current_quote
from app.schemas import PortfolioResponse, PositionResponse

router = APIRouter()

_CASH_2DP = Decimal("0.01")
_PCT_2DP = Decimal("0.01")


@router.get("/portfolio")
async def get_portfolio(
    provider: MarketDataProvider = Depends(get_provider),
    cache: QuoteCache = Depends(get_quote_cache),
    session: AsyncSession = Depends(get_session),
) -> PortfolioResponse:
    account = (await session.execute(select(Account))).scalars().one()
    positions = (
        (await session.execute(select(Position).order_by(Position.symbol)))
        .scalars()
        .all()
    )

    any_stale = False
    enriched: list[PositionResponse] = []
    total_market_value = Decimal("0.00")
    total_unrealized_pl = Decimal("0.00")

    for position in positions:
        # Stale-serve is allowed on reads; raises ProviderUnavailable (-> 503)
        # only when a held symbol has no price and nothing cached.
        entry, stale = await current_quote(position.symbol, provider, cache)
        any_stale = any_stale or stale
        market_value = (entry.price * position.quantity).quantize(_CASH_2DP)
        unrealized_pl = (
            (entry.price - position.avg_cost) * position.quantity
        ).quantize(_CASH_2DP)
        unrealized_pl_pct = (
            ((entry.price - position.avg_cost) / position.avg_cost * 100).quantize(
                _PCT_2DP
            )
            if position.avg_cost
            else Decimal("0.00")
        )
        total_market_value += market_value
        total_unrealized_pl += unrealized_pl
        enriched.append(
            PositionResponse(
                symbol=position.symbol,
                quantity=position.quantity,
                avg_cost=position.avg_cost,
                current_price=entry.price,
                market_value=market_value,
                unrealized_pl=unrealized_pl,
                unrealized_pl_pct=unrealized_pl_pct,
            )
        )

    return PortfolioResponse(
        cash_balance=account.cash_balance,
        total_market_value=total_market_value,
        total_unrealized_pl=total_unrealized_pl,
        total_value=account.cash_balance + total_market_value,
        stale=any_stale,
        positions=enriched,
    )
