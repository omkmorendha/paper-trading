import logging
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.config import get_settings
from app.db import async_session_factory
from app.market_data import ProviderUnavailable, SymbolNotFound
from app.models import Account
from app.routers import account, health, orders, portfolio, quotes, search, transactions
from app.services.orders import InsufficientFunds, InsufficientShares

logger = logging.getLogger("app")


async def seed_account() -> None:
    """Create the single account on first startup; no-op if it exists."""
    async with async_session_factory() as session:
        existing = (await session.execute(select(Account))).scalars().first()
        if existing is None:
            session.add(
                Account(cash_balance=Decimal(get_settings().seed_cash_balance))
            )
            await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await seed_account()
    yield


app = FastAPI(title="Paper Trading", lifespan=lifespan)

app.include_router(health.router, prefix="/api")
app.include_router(quotes.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")
app.include_router(transactions.router, prefix="/api")
app.include_router(account.router, prefix="/api")


@app.exception_handler(InsufficientFunds)
@app.exception_handler(InsufficientShares)
async def order_rejection_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(SymbolNotFound)
async def symbol_not_found_handler(request: Request, exc: SymbolNotFound):
    return JSONResponse(status_code=404, content={"detail": f"unknown symbol: {exc}"})


@app.exception_handler(ProviderUnavailable)
async def provider_unavailable_handler(request: Request, exc: ProviderUnavailable):
    logger.warning("market data provider unavailable: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "market data unavailable"})
