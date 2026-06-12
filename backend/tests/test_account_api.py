import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.models import Account, Position, Transaction
from app.routers import account as account_router


async def _counts(session_factory):
    async with session_factory() as session:
        account = (await session.execute(select(Account))).scalars().one()
        n_positions = len((await session.execute(select(Position))).scalars().all())
        n_txns = len((await session.execute(select(Transaction))).scalars().all())
        return account, n_positions, n_txns


async def test_reset_after_trading(db_client, session_factory):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 10}
    )
    await db_client.post(
        "/api/orders", json={"symbol": "MSFT", "side": "BUY", "quantity": 5}
    )

    r = await db_client.post("/api/account/reset")
    assert r.status_code == 200
    assert r.json()["cash_balance"] == "100000.00"

    account, n_positions, n_txns = await _counts(session_factory)
    assert account.cash_balance.compare(account.cash_balance.__class__("100000.00")) == 0
    assert n_positions == 0
    assert n_txns == 0

    # API views agree
    portfolio = (await db_client.get("/api/portfolio")).json()
    assert portfolio["positions"] == [] and portfolio["total_value"] == "100000.00"
    txns = (await db_client.get("/api/transactions")).json()
    assert txns["total"] == 0


async def test_reset_failure_rolls_back_everything(
    db_client, session_factory, monkeypatch
):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 10}
    )

    # Failure injection: seed value overflows numeric(14,2), so the final step
    # of the reset transaction fails at flush time.
    monkeypatch.setattr(
        account_router,
        "get_settings",
        lambda: Settings(seed_cash_balance="99999999999999999.00"),
    )
    with pytest.raises(DBAPIError):
        await db_client.post("/api/account/reset")

    account, n_positions, n_txns = await _counts(session_factory)
    assert n_positions == 1  # deletes rolled back too
    assert n_txns == 1
    assert str(account.cash_balance) == "97985.50"  # 100000 - 2014.50
