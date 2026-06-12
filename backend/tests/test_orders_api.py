from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.models import Account, Position, Transaction
from tests.conftest import AAPL, SEED_CASH
from tests.integrity import assert_ledger_integrity


async def _state(session_factory):
    async with session_factory() as session:
        account = (await session.execute(select(Account))).scalars().one()
        positions = (await session.execute(select(Position))).scalars().all()
        txns = (await session.execute(select(Transaction))).scalars().all()
        return account, positions, txns


async def _assert_untouched(session_factory):
    account, positions, txns = await _state(session_factory)
    assert account.cash_balance == SEED_CASH
    assert positions == []
    assert txns == []


async def test_buy_happy_path(db_client, session_factory):
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 10}
    )
    assert r.status_code == 201
    data = r.json()
    assert data["side"] == "BUY"
    assert data["price"] == "201.4500"
    assert data["total"] == "2014.50"
    assert data["id"] is not None and data["executed_at"] is not None

    account, positions, _ = await _state(session_factory)
    assert account.cash_balance == SEED_CASH - Decimal("2014.50")
    assert positions[0].quantity == 10
    await assert_ledger_integrity(session_factory)


async def test_sell_happy_path(db_client, session_factory):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 10}
    )
    r = await db_client.post(
        "/api/orders", json={"symbol": "aapl", "side": "SELL", "quantity": 4}
    )
    assert r.status_code == 201
    assert r.json()["side"] == "SELL"
    _, positions, txns = await _state(session_factory)
    assert positions[0].quantity == 6
    assert len(txns) == 2
    await assert_ledger_integrity(session_factory)


async def test_unknown_symbol_422(db_client, session_factory):
    r = await db_client.post(
        "/api/orders", json={"symbol": "ZZZZ", "side": "BUY", "quantity": 1}
    )
    assert r.status_code == 422
    assert "unknown symbol" in r.json()["detail"]
    await _assert_untouched(session_factory)


async def test_bad_quantities_422(db_client, session_factory):
    for quantity in (0, -5, 1.5, "ten"):
        r = await db_client.post(
            "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": quantity}
        )
        assert r.status_code == 422, f"quantity={quantity!r}"
    await _assert_untouched(session_factory)


async def test_insufficient_funds_422_no_state_change(db_client, session_factory):
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 999}
    )
    assert r.status_code == 422
    assert r.json()["detail"] == "insufficient funds"
    await _assert_untouched(session_factory)


async def test_insufficient_shares_422_no_state_change(db_client, session_factory):
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "SELL", "quantity": 1}
    )
    assert r.status_code == 422
    assert r.json()["detail"] == "insufficient shares"
    await _assert_untouched(session_factory)


async def test_provider_down_empty_cache_503(db_client, session_factory, fake_provider):
    fake_provider.fail = True
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    assert r.status_code == 503
    assert r.json()["detail"] == "market data unavailable, order not placed"
    await _assert_untouched(session_factory)


async def test_provider_down_stale_cache_503(
    db_client, session_factory, fake_provider, quote_cache
):
    quote_cache.put(AAPL, fetched_at=datetime.now(timezone.utc) - timedelta(seconds=120))
    fake_provider.fail = True
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    assert r.status_code == 503  # orders never fill stale (D1)
    await _assert_untouched(session_factory)


async def test_provider_down_fresh_cache_fills(db_client, fake_provider, quote_cache):
    quote_cache.put(AAPL)
    fake_provider.fail = True
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    assert r.status_code == 201
    assert r.json()["price"] == "201.4500"


async def test_fresh_cache_skips_provider_call(db_client, fake_provider, quote_cache):
    quote_cache.put(AAPL)
    r = await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    assert r.status_code == 201
    assert fake_provider.call_counts["get_quote"] == 0
