from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Account, Position, Transaction
from app.schemas import AccountResponse

router = APIRouter()


@router.post("/account/reset")
async def reset_account(
    session: AsyncSession = Depends(get_session),
) -> AccountResponse:
    """Wipe trading history and restore seed cash — one atomic transaction
    (spec: Key flows — account reset); any failure rolls back all three steps."""
    async with session.begin():
        account = (
            await session.execute(select(Account).with_for_update())
        ).scalars().one()
        await session.execute(delete(Transaction))
        await session.execute(delete(Position))
        account.cash_balance = Decimal(get_settings().seed_cash_balance)
    return AccountResponse.model_validate(account)
