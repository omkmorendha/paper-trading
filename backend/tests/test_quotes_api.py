from datetime import datetime, timedelta, timezone

from tests.conftest import AAPL


async def test_fresh_quote(client, fake_provider):
    r = await client.get("/api/quotes/AAPL")
    assert r.status_code == 200
    data = r.json()
    assert data["symbol"] == "AAPL"
    # Decimal fields serialize as JSON strings (spec: money rule D5)
    assert data["price"] == "201.4500"
    assert data["prev_close"] == "199.2000"
    assert data["change"] == "2.2500"
    assert data["change_pct"] == "1.13"
    assert data["stale"] is False
    assert "fetched_at" in data


async def test_quote_symbol_is_case_insensitive(client):
    r = await client.get("/api/quotes/aapl")
    assert r.status_code == 200
    assert r.json()["symbol"] == "AAPL"


async def test_unknown_symbol_404(client):
    r = await client.get("/api/quotes/ZZZZ")
    assert r.status_code == 404
    assert "detail" in r.json()


async def test_malformed_symbol_404_not_500(client):
    r = await client.get("/api/quotes/NOT%20A%20SYMBOL!!!")
    assert r.status_code == 404


async def test_cache_hit_within_ttl(client, fake_provider):
    await client.get("/api/quotes/AAPL")
    await client.get("/api/quotes/AAPL")
    assert fake_provider.call_counts["get_quote"] == 1  # acceptance: ≤1 call per TTL


async def test_stale_serve_when_provider_down(client, fake_provider, quote_cache):
    old = datetime.now(timezone.utc) - timedelta(seconds=120)
    quote_cache.put(AAPL, fetched_at=old)
    fake_provider.fail = True
    r = await client.get("/api/quotes/AAPL")
    assert r.status_code == 200
    data = r.json()
    assert data["stale"] is True
    assert data["fetched_at"] == old.isoformat().replace("+00:00", "Z")


async def test_503_when_provider_down_and_nothing_cached(client, fake_provider):
    fake_provider.fail = True
    r = await client.get("/api/quotes/AAPL")
    assert r.status_code == 503
    assert r.json() == {"detail": "market data unavailable"}


async def test_history_happy_path(client):
    r = await client.get("/api/quotes/AAPL/history?range=1mo")
    assert r.status_code == 200
    bars = r.json()
    assert len(bars) == 3
    assert bars[0]["open"] == "200.0000"
    assert bars[0]["timestamp"].startswith("2026-06-10T13:30:00")


async def test_history_bad_range_422(client):
    r = await client.get("/api/quotes/AAPL/history?range=3mo")
    assert r.status_code == 422
    assert "invalid range" in r.json()["detail"]


async def test_history_unknown_symbol_404(client):
    r = await client.get("/api/quotes/ZZZZ/history?range=1mo")
    assert r.status_code == 404


async def test_history_503_when_provider_down(client, fake_provider):
    fake_provider.fail = True
    r = await client.get("/api/quotes/AAPL/history?range=1mo")
    assert r.status_code == 503


async def test_search_results(client):
    r = await client.get("/api/search?q=appl")
    assert r.status_code == 200
    results = r.json()
    assert {"symbol": "AAPL", "name": "Apple Inc.", "exchange": "NMS"} in results


async def test_search_no_matches_empty_list(client):
    r = await client.get("/api/search?q=zzzznothing")
    assert r.status_code == 200
    assert r.json() == []


async def test_search_503_when_provider_down(client, fake_provider):
    fake_provider.fail = True
    r = await client.get("/api/search?q=appl")
    assert r.status_code == 503
