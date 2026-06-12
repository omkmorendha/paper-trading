import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account, Position, Side, Transaction

logger = logging.getLogger("app.orders")

_CASH_2DP = Decimal("0.01")
_PRICE_4DP = Decimal("0.0001")


class InsufficientFunds(Exception):
    """BUY total exceeds the account's cash balance."""


class InsufficientShares(Exception):
    """SELL quantity exceeds the held position (no short selling)."""


async def execute_order(
    session: AsyncSession, symbol: str, side: Side, quantity: int, price: Decimal
) -> Transaction:
    """Validate and fill a market order atomically (spec: Key flows — order
    execution). The caller resolves a fresh price first; this function owns the
    DB transaction. The account row is locked with SELECT ... FOR UPDATE so
    concurrent orders serialize; rejections raise before any mutation, and the
    transaction context rolls back on exception — no state change on rejection.
    """
    async with session.begin():
        account = (
            await session.execute(select(Account).with_for_update())
        ).scalars().one()
        position = (
            await session.execute(
                select(Position).where(
                    Position.account_id == account.id, Position.symbol == symbol
                )
            )
        ).scalars().one_or_none()

        total = (price * quantity).quantize(_CASH_2DP)

        if side is Side.BUY:
            if account.cash_balance < total:
                raise InsufficientFunds("insufficient funds")
            account.cash_balance -= total
            if position is None:
                session.add(
                    Position(
                        account_id=account.id,
                        symbol=symbol,
                        quantity=quantity,
                        avg_cost=price,
                    )
                )
            else:
                new_quantity = position.quantity + quantity
                position.avg_cost = (
                    (position.avg_cost * position.quantity + price * quantity)
                    / new_quantity
                ).quantize(_PRICE_4DP)
                position.quantity = new_quantity
        else:
            if position is None or position.quantity < quantity:
                raise InsufficientShares("insufficient shares")
            account.cash_balance += total
            # avg_cost unchanged on partial sells (spec)
            position.quantity -= quantity
            if position.quantity == 0:
                await session.delete(position)

        txn = Transaction(
            account_id=account.id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            total=total,
        )
        session.add(txn)
        await session.flush()
        await session.refresh(txn)  # load server-generated executed_at

        logger.info(
            "fill: %s %s %d @ %s total=%s cash=%s",
            side.value,
            symbol,
            quantity,
            price,
            total,
            account.cash_balance,
        )
    return txn
