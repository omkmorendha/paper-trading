# Paper Trading App — Spec v0

**Status:** Draft v0 — 2026-06-12
**Scope:** Single-user paper trading of US equities with market orders only.

## 1. Overview

A personal paper trading app. The user gets a simulated cash account, can look up
stock quotes, place market buy/sell orders that fill immediately at the latest
fetched price, and track their portfolio value and P&L over time. No real money,
no broker integration.

## 2. Goals (v0)

- Place market buy/sell orders for US-listed equities by ticker symbol.
- View current portfolio: cash balance, open positions, per-position and total P&L.
- View transaction history.
- View a quote and basic price chart for any symbol.
- Run the whole app with `docker compose up`.

## 3. Non-goals (v0)

Explicitly out of scope; some are candidates for v1:

- Limit / stop / stop-limit orders (requires background price-watching loop).
- Authentication and multi-user support (single implicit account).
- Real-time / streaming prices (yfinance data is delayed ~15 min).
- Short selling, margin, fractional shares.
- Options, crypto, non-US markets.
- Dividends, stock splits, corporate-action adjustments.
- Commissions and fees (all trades are free).
- Market-hours enforcement (orders fill anytime at the last available price).

## 4. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Market data | `yfinance` (pinned version) | Wrapped behind a `MarketDataProvider` interface so it can be swapped later. |
| Backend | Python 3.12, FastAPI, uvicorn | Async throughout. |
| ORM | SQLAlchemy 2.0 (async, `asyncpg`) | Alembic for migrations. Separate Pydantic schemas for the API layer. |
| Database | PostgreSQL 16 | Named Docker volume for persistence. |
| Frontend | React + Vite + TypeScript | Talks to backend via REST. |
| Orchestration | Docker Compose, 3 services | `frontend`, `backend`, `db`. Dev mode uses source volume mounts + hot reload. |

## 5. Domain model

### 5.1 Account

Single account seeded on first startup.

| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| cash_balance | numeric(14,2) | Seeded at **$100,000.00** |
| created_at | timestamptz | |

### 5.2 Position

One row per currently-held symbol. Updated transactionally with each fill.
Deleted (or zeroed) when quantity reaches 0.

| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| account_id | int FK → account | |
| symbol | varchar | Uppercase ticker, unique per account |
| quantity | int | Whole shares only, > 0 |
| avg_cost | numeric(14,4) | Weighted average cost basis |
| updated_at | timestamptz | |

### 5.3 Transaction

Append-only ledger; never updated or deleted. Positions and cash must always be
derivable from this table (used as an integrity check, not the read path).

| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| account_id | int FK → account | |
| symbol | varchar | |
| side | enum: BUY, SELL | |
| quantity | int | > 0 |
| price | numeric(14,4) | Fill price per share |
| total | numeric(14,2) | quantity × price |
| executed_at | timestamptz | |

### 5.4 Quote cache

In-memory only for v0 (dict in the backend process): `{symbol: (price, fetched_at)}`
with a **60-second TTL**. No DB table. Lost on restart — acceptable.

## 6. Order execution model (market orders only)

1. Client submits `POST /api/orders` with `{symbol, side, quantity}`.
2. Backend fetches the current price (cache-first; on miss, fetch from yfinance).
   - If yfinance returns no price for the symbol → reject with 422.
3. Validation:
   - `quantity` is a positive integer.
   - **BUY:** `cash_balance ≥ quantity × price`, else reject 422 ("insufficient funds").
   - **SELL:** existing position with `quantity ≥` requested quantity, else reject 422
     ("insufficient shares"). No short selling.
4. Fill is immediate and atomic (single DB transaction):
   - Insert `Transaction` row at the fetched price.
   - BUY: decrement cash, upsert position with new weighted `avg_cost`.
   - SELL: increment cash, decrement position quantity (delete row at 0). `avg_cost`
     unchanged on partial sells.
5. Response returns the executed transaction (fill price included).

Known simplification: fills use delayed prices and ignore market hours, spread,
and slippage. This is documented app behavior, not a bug.

## 7. API (REST, JSON)

All routes under `/api`.

| Method & path | Purpose |
|---|---|
| `GET /quotes/{symbol}` | Current (cached) price, change, change % for a symbol. 404 if unknown. |
| `GET /quotes/{symbol}/history?range=1mo` | OHLC history for charting. Ranges: `1d, 5d, 1mo, 6mo, 1y, 5y`. |
| `GET /search?q=appl` | Symbol/name lookup (yfinance search) for the trade-page typeahead. |
| `GET /portfolio` | Cash balance, positions enriched with current price, market value, unrealized P&L ($ and %), and portfolio totals. |
| `POST /orders` | Place a market order `{symbol, side, quantity}`. Returns the executed transaction. |
| `GET /transactions?limit=&offset=` | Paginated transaction history, newest first. |
| `GET /healthz` | Liveness check (used by compose healthcheck). |

Errors use a consistent shape: `{"detail": "human-readable message"}` with
appropriate 4xx status codes.

## 8. Frontend (3 views)

1. **Dashboard** (`/`) — portfolio summary cards (total value, cash, total unrealized
   P&L), positions table (symbol, qty, avg cost, current price, market value, P&L $/%).
   Each symbol links to its trade page.
2. **Trade** (`/trade/:symbol?`) — symbol search with typeahead, current quote,
   price chart with range selector, order form (side, quantity, estimated cost/proceeds,
   submit). Shows fill confirmation or rejection reason.
3. **History** (`/history`) — paginated transaction table.

Polling: dashboard and trade pages refresh quotes every 60s (matches cache TTL).
No websockets in v0.

## 9. Project structure

```
paper-trading/
├── docker-compose.yml
├── SPEC.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic/                  # migrations
│   └── app/
│       ├── main.py               # FastAPI app, routers, startup seed
│       ├── config.py             # settings via env vars
│       ├── db.py                 # async engine/session
│       ├── models.py             # SQLAlchemy models
│       ├── schemas.py            # Pydantic request/response models
│       ├── market_data.py        # MarketDataProvider interface + yfinance impl + cache
│       ├── routers/              # quotes, portfolio, orders, transactions
│       └── services/
│           └── orders.py         # execution logic (validate + fill, atomic)
└── frontend/
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── api/                  # typed API client
        ├── pages/                # Dashboard, Trade, History
        └── components/
```

## 10. Docker / runtime

- `docker compose up` starts all three services.
- **db:** `postgres:16`, named volume `pgdata`, healthcheck via `pg_isready`.
- **backend:** depends on db (healthy). Dev: source mounted, `uvicorn --reload`.
  Runs Alembic migrations and seeds the account on startup. Env: `DATABASE_URL`.
- **frontend:** Dev: source mounted, `vite dev` on port 5173, proxying `/api` to the
  backend. (Prod build → nginx static serving is a v1 concern.)
- Ports: frontend `5173`, backend `8000`, postgres `5432` (exposed for debugging).

## 11. Acceptance criteria

- [ ] `docker compose up` from a clean checkout brings up all services; app usable at `http://localhost:5173`.
- [ ] Fresh account starts with $100,000 cash and no positions.
- [ ] Buying then partially selling a symbol yields correct cash, quantity, avg cost, and ledger entries.
- [ ] Buy exceeding cash and sell exceeding holdings are rejected with clear messages and no state change.
- [ ] Unknown symbol returns a clean 404/422, not a 500.
- [ ] Portfolio P&L matches: `(current price − avg cost) × quantity` per position.
- [ ] Data survives `docker compose down && docker compose up` (named volume).
- [ ] Quote requests for the same symbol within 60s hit the cache (≤1 yfinance call).

## 12. Open questions (deferred, not blockers)

- Realized P&L tracking (needs lot accounting or per-sale snapshots) — v1.
- Portfolio value history chart (needs periodic snapshots) — v1.
- Fractional shares — would change `quantity` to numeric everywhere.
