import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Account, Position, Side, Transaction
from app.services.orders import InsufficientFunds, InsufficientShares, execute_order
from tests.conftest import SEED_CASH
from tests.integrity import assert_ledger_integrity


async def _state(session):
    account = (await session.execute(select(Account))).scalars().one()
    positions = (await session.execute(select(Position))).scalars().all()
    txns = (await session.execute(select(Transaction))).scalars().all()
    return account, positions, txns


async def test_buy_creates_position_and_ledger_row(db_session, seeded_account):
    txn = await execute_order(db_session, "AAPL", Side.BUY, 10, Decimal("201.4500"))
    assert txn.id is not None
    assert txn.total == Decimal("2014.50")
    assert txn.executed_at is not None

    account, positions, txns = await _state(db_session)
    assert account.cash_balance == SEED_CASH - Decimal("2014.50")
    assert len(positions) == 1
    assert positions[0].symbol == "AAPL"
    assert positions[0].quantity == 10
    assert positions[0].avg_cost == Decimal("201.4500")
    assert len(txns) == 1


async def test_weighted_avg_cost_across_buys_4dp(db_session, seeded_account):
    await execute_order(db_session, "AAPL", Side.BUY, 1, Decimal("100.0000"))
    await execute_order(db_session, "AAPL", Side.BUY, 2, Decimal("100.5000"))
    position = (await db_session.execute(select(Position))).scalars().one()
    # (100 + 201) / 3 = 100.3333... -> 4 dp
    assert position.avg_cost == Decimal("100.3333")
    assert position.quantity == 3


async def test_partial_sell_keeps_avg_cost(db_session, seeded_account):
    await execute_order(db_session, "AAPL", Side.BUY, 10, Decimal("100.0000"))
    await execute_order(db_session, "AAPL", Side.SELL, 4, Decimal("110.0000"))
    account, positions, txns = await _state(db_session)
    assert positions[0].quantity == 6
    assert positions[0].avg_cost == Decimal("100.0000")  # unchanged on partial sell
    assert account.cash_balance == SEED_CASH - Decimal("1000.00") + Decimal("440.00")
    assert len(txns) == 2


async def test_sell_to_zero_deletes_position(db_session, seeded_account):
    await execute_order(db_session, "AAPL", Side.BUY, 5, Decimal("100.0000"))
    await execute_order(db_session, "AAPL", Side.SELL, 5, Decimal("100.0000"))
    account, positions, _ = await _state(db_session)
    assert positions == []
    assert account.cash_balance == SEED_CASH


async def test_insufficient_funds_no_state_change(db_session, seeded_account):
    with pytest.raises(InsufficientFunds):
        await execute_order(db_session, "AAPL", Side.BUY, 1000, Decimal("200.0000"))
    account, positions, txns = await _state(db_session)
    assert account.cash_balance == SEED_CASH
    assert positions == []
    assert txns == []


async def test_insufficient_shares_no_position(db_session, seeded_account):
    with pytest.raises(InsufficientShares):
        await execute_order(db_session, "AAPL", Side.SELL, 1, Decimal("100.0000"))
    _, positions, txns = await _state(db_session)
    assert positions == []
    assert txns == []


async def test_insufficient_shares_partial_no_state_change(db_session, seeded_account):
    await execute_order(db_session, "AAPL", Side.BUY, 3, Decimal("100.0000"))
    with pytest.raises(InsufficientShares):
        await execute_order(db_session, "AAPL", Side.SELL, 4, Decimal("100.0000"))
    account, positions, txns = await _state(db_session)
    assert positions[0].quantity == 3
    assert account.cash_balance == SEED_CASH - Decimal("300.00")
    assert len(txns) == 1  # only the buy


async def test_total_quantized_to_cents(db_session, seeded_account):
    txn = await execute_order(db_session, "AAPL", Side.BUY, 3, Decimal("100.0001"))
    assert txn.total == Decimal("300.00")  # 300.0003 -> 2 dp


async def test_concurrent_buys_serialize_on_account_lock(session_factory, seeded_account):
    async def buy():
        async with session_factory() as session:
            return await execute_order(
                session, "AAPL", Side.BUY, 10, Decimal("100.0000")
            )

    await asyncio.gather(buy(), buy())

    async with session_factory() as session:
        account, positions, txns = await _state(session)
    assert account.cash_balance == SEED_CASH - Decimal("2000.00")
    assert positions[0].quantity == 20
    assert len(txns) == 2
    await assert_ledger_integrity(session_factory)
