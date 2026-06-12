from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.market_data import Quote
from tests.conftest import AAPL


async def test_empty_portfolio(db_client):
    r = await db_client.get("/api/portfolio")
    assert r.status_code == 200
    data = r.json()
    assert data["cash_balance"] == "100000.00"
    assert data["total_market_value"] == "0.00"
    assert data["total_unrealized_pl"] == "0.00"
    assert data["total_value"] == "100000.00"
    assert data["stale"] is False
    assert data["positions"] == []


async def test_enriched_positions_and_totals(db_client, quote_cache):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 10}
    )
    # price moves up $10 after the fill
    quote_cache.put(Quote("AAPL", Decimal("211.4500"), Decimal("199.2000")))

    r = await db_client.get("/api/portfolio")
    assert r.status_code == 200
    data = r.json()
    [p] = data["positions"]
    assert p["symbol"] == "AAPL"
    assert p["quantity"] == 10
    assert p["avg_cost"] == "201.4500"
    assert p["current_price"] == "211.4500"
    assert p["market_value"] == "2114.50"
    # (211.45 - 201.45) * 10, spec acceptance: (current - avg_cost) * qty
    assert p["unrealized_pl"] == "100.00"
    assert p["unrealized_pl_pct"] == "4.96"

    assert data["cash_balance"] == "97985.50"
    assert data["total_market_value"] == "2114.50"
    assert data["total_unrealized_pl"] == "100.00"
    assert data["total_value"] == "100100.00"  # 97985.50 + 2114.50
    assert data["stale"] is False


async def test_stale_flag_when_provider_down(db_client, fake_provider, quote_cache):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    quote_cache.put(AAPL, fetched_at=datetime.now(timezone.utc) - timedelta(seconds=120))
    fake_provider.fail = True

    r = await db_client.get("/api/portfolio")
    assert r.status_code == 200
    assert r.json()["stale"] is True


async def test_503_when_held_symbol_has_no_price_and_no_cache(
    db_client, fake_provider, quote_cache
):
    await db_client.post(
        "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
    )
    quote_cache._entries.clear()  # simulate restart: cache lost
    fake_provider.fail = True

    r = await db_client.get("/api/portfolio")
    assert r.status_code == 503
