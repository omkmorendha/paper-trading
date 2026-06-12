from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI
from sqlalchemy import select

from app.config import get_settings
from app.db import async_session_factory
from app.models import Account
from app.routers import health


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
