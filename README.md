# Paper Trading

Single-user paper trading app for US equities — a simulated $100,000 cash account,
market orders filled at the latest fetched (delayed ~15 min) price, portfolio P&L,
and an append-only transaction ledger. No real money, no broker.

- Spec: [SPEC.md](SPEC.md) · Design/implementation artifacts: [features/paper-trading-v0/](features/paper-trading-v0/)
- Stack: FastAPI + SQLAlchemy 2 (async) + PostgreSQL 16 · React + Vite + TS + Tailwind v4 · Docker Compose
- Market data: yfinance behind a `MarketDataProvider` interface, 60-second in-process quote cache

## Run

```sh
docker compose up
```

| Service  | URL                              | Notes                                  |
|----------|----------------------------------|----------------------------------------|
| frontend | http://localhost:5173            | the app                                |
| backend  | http://localhost:8000/api        | REST API (`/healthz`, `/docs`)         |
| db       | localhost:5432 (`paper`/`paper`) | exposed for debugging; volume `pgdata` |

First startup runs Alembic migrations and seeds the account at **$100,000.00**.
Data persists across `docker compose down`/`up` (named volume `pgdata`;
`down -v` wipes it). Both app services mount source with hot reload — this is
the dev stack; a production build is a v1 concern.

**Reset:** the Dashboard's *Reset account* button (confirm-guarded) wipes
positions + history and restores $100k. Equivalent: `curl -X POST localhost:8000/api/account/reset`.

**Outage behavior:** if Yahoo Finance is unreachable, quotes/portfolio serve the
last cached price flagged `stale` (amber badge in the UI); orders are rejected
with 503 — fills never use stale prices.

## Backend tests

Backend uses [uv](https://docs.astral.sh/uv/). With the compose db running:

```sh
cd backend
uv sync
uv run pytest
```

Integration tests create and use a separate `paper_test` database on the compose
Postgres (override with `TEST_DATABASE_URL`). Trading scenarios assert ledger
integrity: cash and positions are recomputed from the transaction ledger and
compared against materialized state.

## Layout

```
backend/
  app/
    main.py            FastAPI app, routers, startup seed, exception handlers
    config.py          pydantic-settings (DATABASE_URL, cache TTL, pagination)
    db.py              async engine/session
    models.py          account, position, transaction (append-only ledger)
    schemas.py         Pydantic request/response models (Decimal -> JSON strings)
    market_data.py     MarketDataProvider ABC, YFinanceProvider, QuoteCache, FakeProvider
    routers/           quotes, search, orders, portfolio, transactions, account, health
    services/orders.py order execution: validate + atomic fill under account row lock
  tests/               pytest: unit (execution math) + API integration (real Postgres)
frontend/
  src/api/             typed client, TanStack Query hooks, money formatting
  src/components/      Layout, PositionsTable, PriceChart, SymbolSearch, OrderForm, …
  src/pages/           Dashboard, Trade, History
features/paper-trading-v0/   design.html, spec.md, checklist.md
```

## Acceptance criteria (SPEC.md §11)

All verified against a clean stack on 2026-06-12 (see `features/paper-trading-v0/checklist.md`):

- [x] `docker compose up` from a clean checkout brings up all services; app usable at `http://localhost:5173`
- [x] Fresh account starts with $100,000 cash and no positions
- [x] Buying then partially selling yields correct cash, quantity, avg cost, and ledger entries
- [x] Buy exceeding cash / sell exceeding holdings rejected with clear messages and no state change
- [x] Unknown symbol returns a clean 404/422, not a 500
- [x] Portfolio P&L matches `(current price − avg cost) × quantity` per position
- [x] Data survives `docker compose down && docker compose up`
- [x] Quote requests for the same symbol within 60s hit the cache (≤1 yfinance call)
