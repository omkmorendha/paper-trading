async def _place_orders(db_client, n: int):
    for _ in range(n):
        r = await db_client.post(
            "/api/orders", json={"symbol": "AAPL", "side": "BUY", "quantity": 1}
        )
        assert r.status_code == 201


async def test_newest_first_with_defaults(db_client):
    await _place_orders(db_client, 3)
    r = await db_client.get("/api/transactions")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 3
    assert data["limit"] == 50  # settings default
    assert data["offset"] == 0
    ids = [t["id"] for t in data["items"]]
    assert ids == sorted(ids, reverse=True)  # newest first


async def test_pagination_window(db_client):
    await _place_orders(db_client, 3)
    r = await db_client.get("/api/transactions?limit=2&offset=0")
    page1 = r.json()
    assert len(page1["items"]) == 2 and page1["total"] == 3
    r = await db_client.get("/api/transactions?limit=2&offset=2")
    page2 = r.json()
    assert len(page2["items"]) == 1 and page2["total"] == 3
    assert page1["items"][0]["id"] > page2["items"][0]["id"]


async def test_limit_above_max_422(db_client):
    r = await db_client.get("/api/transactions?limit=201")
    assert r.status_code == 422


async def test_bad_params_422(db_client):
    assert (await db_client.get("/api/transactions?limit=0")).status_code == 422
    assert (await db_client.get("/api/transactions?limit=-1")).status_code == 422
    assert (await db_client.get("/api/transactions?offset=-5")).status_code == 422


async def test_empty_page(db_client):
    r = await db_client.get("/api/transactions")
    assert r.status_code == 200
    assert r.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}
