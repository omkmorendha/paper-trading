# Spec: Paper Trading App v0

**Status:** Accepted 2026-06-12 · **Design doc:** ./design.html · **Source:** ../../SPEC.md (Draft v0)

## Summary

A personal, single-user paper trading app for US-listed equities. The user gets a simulated
cash account seeded at $100,000.00, looks up quotes and OHLC charts, places **market orders
only** that fill immediately at the latest fetched price, and tracks portfolio value,
unrealized P&L, and transaction history. No real money, no broker integration. The whole
stack runs with `docker compose up`.

## Goals / Non-goals

**Goals (v0):**
- Market buy/sell orders by ticker symbol, filled synchronously in the HTTP request.
- Portfolio view: cash, positions, per-position and total unrealized P&L.
- Paginated transaction history.
- Quote + OHLC price chart for any symbol with range selection (1d, 5d, 1mo, 6mo, 1y, 5y).
- Account reset to a fresh $100k (API + confirm-guarded dashboard button).
- `docker compose up` brings up everything; data survives `down`/`up`.

**Non-goals (v0):** limit/stop orders; auth/multi-user; real-time prices (yfinance is
delayed ~15 min); short selling, margin, fractional shares; options/crypto/non-US markets;
dividends/splits/corporate actions; commissions; market-hours enforcement; realized P&L;
portfolio-value history; prod frontend build.

**Documented simplification, not a bug:** fills use delayed prices and ignore market hours,
spread, and slippage.

## Architecture

Three Docker Compose services. Greenfield — every component is new.

```
┌─────────────────────────── docker compose ───────────────────────────┐
│                                                                       │
│  ┌────────────┐  /api proxy   ┌──────────────────────┐    ┌────────┐  │
│  │  frontend  │ ────────────▶ │       backend        │───▶│   db   │  │
│  │ vite :5173 │               │ FastAPI/uvicorn :8000│    │ pg:5432│  │
│  └────────────┘               │                      │    └────────┘  │
│                               │  routers/            │   volume:      │
│                               │   quotes portfolio   │   pgdata       │
│                               │   orders transactions│                │
│                               │   account  health    │                │
│                               │      │               │                │
│                               │  services/orders.py  │                │
│                               │      │               │                │
│                               │  market_data.py      │                │
│                               │   MarketDataProvider │──▶ Yahoo Finance
│                               │   YFinanceProvider   │   (yfinance in
│                               │   QuoteCache (dict)  │    to_thread)
│                               └──────────────────────┘                │
└───────────────────────────────────────────────────────────────────────┘
```

| Component | Responsibility |
|---|---|
| `frontend` | React + Vite + TypeScript SPA. TanStack Query for data (60s polling, post-order invalidation), Tailwind CSS, lightweight-charts for the price chart. Vite dev server proxies `/api` → `backend:8000`. |
| `backend` | Python 3.12, FastAPI, uvicorn (single worker — required by the in-process cache). Entrypoint runs `alembic upgrade head` then uvicorn; FastAPI startup hook seeds the account idempotently. Dependency management with **uv** (`uv.lock` committed, Dockerfile uses `uv sync`). |
| `db` | `postgres:16`, named volume `pgdata`, `pg_isready` healthcheck; backend waits on healthy. |
| `routers/` | HTTP layer only: Pydantic validation, call services, map domain exceptions to status codes via centralized exception handlers. Modules: quotes, portfolio, orders, transactions, account, health. |
| `services/orders.py` | Order execution: validation + atomic fill in one DB transaction. The only place trading state is mutated. |
| `market_data.py` | `MarketDataProvider` ABC, `YFinanceProvider` (every yfinance call inside `asyncio.to_thread`, floats → `Decimal` at the boundary), `QuoteCache`, `FakeProvider` for tests. |
| `models.py` / `schemas.py` | SQLAlchemy 2.0 async ORM models (asyncpg) vs. Pydantic request/response models — kept separate. |

**Money rule (D5):** `Decimal` end-to-end. Prices quantize to 4 dp, cash/totals to 2 dp.
Pydantic serializes `Decimal` as **JSON strings**; the frontend treats them as opaque strings
formatted with `Intl.NumberFormat` (client-side arithmetic only for display estimates).

**Ports:** frontend 5173, backend 8000, postgres 5432 (exposed for debugging).
**Config:** `config.py` via pydantic-settings; env vars include `DATABASE_URL`,
`QUOTE_CACHE_TTL_SECONDS` (default 60), pagination default/max limits (50/200).

## Data model

One initial Alembic migration creates all tables and the side enum.

### account — single row, seeded on startup (insert-if-absent)
| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| cash_balance | numeric(14,2) | Seeded at $100,000.00 |
| created_at | timestamptz | |

### position — one row per held symbol; deleted when quantity hits 0
| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| account_id | int FK → account | |
| symbol | varchar | Uppercase; `UNIQUE (account_id, symbol)` |
| quantity | int | Whole shares; `CHECK (quantity > 0)` |
| avg_cost | numeric(14,4) | Weighted average cost basis |
| updated_at | timestamptz | |

### transaction — append-only ledger of fills; never updated (truncated only by account reset)
| Field | Type | Notes |
|---|---|---|
| id | int PK | |
| account_id | int FK → account | |
| symbol | varchar | Uppercase |
| side | enum BUY, SELL | Postgres enum |
| quantity | int | `CHECK (quantity > 0)` |
| price | numeric(14,4) | Fill price per share |
| total | numeric(14,2) | quantity × price, quantized to cents |
| executed_at | timestamptz | Index `(account_id, executed_at DESC)` |

Positions and cash must always be derivable from the ledger; integration tests assert this
after every trading scenario (R4). No status field — the ledger records fills only (R3).

### Quote cache — in-memory dict, NOT a table
```python
@dataclass
class CachedQuote:
    symbol: str          # uppercase
    price: Decimal       # last trade price, 4 dp
    prev_close: Decimal  # previous session close, 4 dp
    fetched_at: datetime # UTC; FRESH if now - fetched_at <= TTL (60s)

# QuoteCache:  get(symbol) -> entry even if expired
#              get_fresh(symbol) -> None past TTL
#              put(quote)
```
Expired entries are kept (not evicted) so reads can serve them with `stale: true` during
provider outages. Process-local, single-worker; lost on restart — accepted.

## Interfaces

### MarketDataProvider (the swap-later seam)

```python
# market_data.py
class SymbolNotFound(Exception): ...      # provider doesn't recognize the symbol
class ProviderUnavailable(Exception): ... # network failure, rate limit, upstream breakage

class Quote(NamedTuple):
    symbol: str
    price: Decimal
    prev_close: Decimal

class OHLCBar(NamedTuple):
    timestamp: datetime   # bar open time, UTC
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal

class SymbolMatch(NamedTuple):
    symbol: str           # "AAPL" — fills the order form on select
    name: str             # "Apple Inc." — shown in the typeahead row
    exchange: str         # "NMS" — display only

class MarketDataProvider(ABC):
    async def get_quote(self, symbol: str) -> Quote: ...
    async def get_history(self, symbol: str, range_: str) -> list[OHLCBar]: ...
    async def search(self, query: str) -> list[SymbolMatch]: ...
```

Exception contract: `SymbolNotFound` → 404 (quotes/history) or 422 (orders);
`ProviderUnavailable` → 503 or stale-serve per route (see flows).

### REST API — all under `/api`; errors are `{"detail": "human-readable message"}`

| Method & path | Purpose | Errors |
|---|---|---|
| `GET /quotes/{symbol}` | Price, change, change %, `stale` flag, `fetched_at`. | 404 unknown; 503 provider down and nothing cached |
| `GET /quotes/{symbol}/history?range=1mo` | OHLC bars. Ranges: 1d, 5d, 1mo, 6mo, 1y, 5y. | 404 unknown; 422 bad range; 503 provider down |
| `GET /search?q=appl` | Typeahead lookup; `[]` for no matches. | 503 provider down (UI degrades silently) |
| `GET /portfolio` | Cash, enriched positions (current price, market value, unrealized P&L $ and %), totals, top-level `stale` flag. | 503 only if a held symbol has no price and no cache |
| `POST /orders` | Market order `{symbol, side, quantity}` → executed transaction (201). | 422 unknown symbol / bad quantity / insufficient funds / insufficient shares; 503 no fresh price (never fills stale) |
| `GET /transactions?limit=&offset=` | `{items, total, limit, offset}`, newest first. Default limit 50, max 200. | 422 bad params |
| `POST /account/reset` | Truncate transactions+positions, cash → $100,000.00. Returns fresh account. | — |
| `GET /healthz` | Liveness; checks DB connectivity. | 503 DB unreachable |

Representative shapes (all Decimal fields are JSON strings):

```
GET /api/quotes/AAPL → { "symbol": "AAPL", "price": "201.4500", "prev_close": "199.2000",
                         "change": "2.2500", "change_pct": "1.13",
                         "stale": false, "fetched_at": "2026-06-12T15:04:05Z" }

POST /api/orders ← { "symbol": "AAPL", "side": "BUY", "quantity": 10 }
             201 → { "id": 17, "symbol": "AAPL", "side": "BUY", "quantity": 10,
                     "price": "201.4500", "total": "2014.50",
                     "executed_at": "2026-06-12T15:04:06Z" }

GET /api/portfolio → { "cash_balance": "97985.50", "total_market_value": "2014.50",
                       "total_unrealized_pl": "0.00", "total_value": "100000.00",
                       "stale": false,
                       "positions": [ { "symbol": "AAPL", "quantity": 10,
                         "avg_cost": "201.4500", "current_price": "201.4500",
                         "market_value": "2014.50", "unrealized_pl": "0.00",
                         "unrealized_pl_pct": "0.00" } ] }
```

### History range → yfinance interval mapping
| range | 1d | 5d | 1mo | 6mo | 1y | 5y |
|---|---|---|---|---|---|---|
| interval | 5m | 30m | 1d | 1d | 1d | 1wk |

Subject to the milestone-2 spike (R1) — correct here and in design.html if any interval fails.

## Key flows

### Order execution (`POST /orders`)
1. Pydantic validates: quantity is a positive int, side ∈ {BUY, SELL}, symbol uppercased and
   matched against `^[A-Z.\-]{1,10}$`.
2. Price: `QuoteCache.get_fresh(symbol)`; on miss, live `get_quote()` (cached on success).
   `SymbolNotFound` → 422. No fresh price obtainable (`ProviderUnavailable`, cache stale or
   empty) → **503 "market data unavailable, order not placed"**. Orders never fill stale (D1).
3. One DB transaction, opened with `SELECT … FOR UPDATE` on the account row (D2 — serializes
   concurrent orders):
   - **BUY:** require `cash_balance ≥ quantity × price` else 422 "insufficient funds".
     Decrement cash; upsert position with
     `avg_cost' = (old_qty × old_avg + qty × price) / (old_qty + qty)`, Decimal, 4 dp.
   - **SELL:** require position with `quantity ≥` requested else 422 "insufficient shares".
     Increment cash; decrement quantity; **delete the row at 0**; avg_cost unchanged on
     partial sells. No short selling.
   - Insert the transaction row (same DB transaction — ledger and state can't diverge).
4. Rejections roll back with **no state change**. Response: the executed transaction, 201.
   Frontend invalidates portfolio + transactions queries on success.

### Quote serving & outage degradation (D1)
- Fresh cache hit → return `stale: false`. Miss → live fetch in `asyncio.to_thread` → cache.
- On `ProviderUnavailable`: `GET /quotes` and `GET /portfolio` serve the expired entry with
  `stale: true` and its original `fetched_at` (UI shows a stale badge); 503 only when nothing
  is cached. `POST /orders` fails closed (503). History/search → 503.
- Frontend polls quotes/portfolio every 60s (matches TTL): steady state ≤ 1 yfinance call per
  symbol per minute.

### Account reset (`POST /account/reset`)
One atomic DB transaction: delete all transactions, delete all positions, set
`cash_balance = 100000.00` — any failure rolls back all three. Quote cache untouched.
Frontend invalidates all queries.

### Startup
db healthy (`pg_isready`) → backend entrypoint runs `alembic upgrade head` → uvicorn starts →
FastAPI startup hook seeds account if absent → frontend vite dev proxies `/api`.

## Reuse map

Greenfield project — no existing code; every component is new by necessity.

## Cross-cutting

- **Error handling:** domain exceptions (`SymbolNotFound`, `ProviderUnavailable`,
  `InsufficientFunds`, `InsufficientShares`) mapped to HTTP responses by centralized FastAPI
  exception handlers; routers never hand-build error bodies. Unexpected errors → 500 with a
  generic detail, traceback to logs only.
- **Security/auth:** none in v0 (single implicit account, localhost/LAN). No CORS needed —
  vite proxies same-origin. Symbols validated before reaching yfinance.
- **Observability:** stdlib structured logging — every fill (symbol, side, qty, price,
  resulting cash) and every provider failure (exception class). No metrics/tracing.
- **Testing (D8, backend-focused):**
  - *Unit (pytest):* order execution math — weighted avg cost over multiple buys, partial
    sells, position deletion at 0, insufficient funds/shares rejections with no state change,
    Decimal quantization. Uses `FakeProvider`.
  - *API integration (pytest + httpx.AsyncClient, real Postgres, FakeProvider via dependency
    override):* every route's happy path and each documented error code, pagination, the
    stale-quote path (provider forced to fail with a primed cache), reset, and the SPEC §11
    acceptance flows. **Ledger integrity assertion (R4):** after every trading scenario,
    recompute cash and positions from the ledger and assert they equal the materialized rows.
  - *Frontend:* no automated tests in v0; SPEC §11 criteria are the manual smoke checklist.
- **Version control (R5):** `git init` at milestone 1; commit after every completed checklist
  task, at least one commit per milestone.

## Decisions log

| # | Decision | Rationale | Source |
|---|---|---|---|
| D1 | Outage policy: reads serve expired cache with `stale: true`; orders fail closed (503) | Portfolio stays visible during yfinance outages without filling at bad prices | Design Q&A |
| D2 | `SELECT … FOR UPDATE` on the account row in the fill transaction | Two tabs / double-click can race the cash check; lock costs one line | Design Q&A |
| D3 | Account reset in v0: `POST /account/reset` + confirm-guarded dashboard button | Otherwise resetting means dropping the Docker volume by hand | Design Q&A |
| D4 | TanStack Query for frontend data | 60s polling + invalidate-after-order is its sweet spot; hand-rolled useEffect is the known failure mode | Design Q&A |
| D5 | `Decimal` end-to-end; 4 dp prices, 2 dp cash; JSON strings over the wire | No float drift in money math, ever | Design Q&A |
| D6 | lightweight-charts for the price chart | Purpose-built financial OHLC at ~45kb; Recharts/Chart.js lack first-class candlesticks | Design Q&A |
| D7 | Tailwind CSS, no component library | Fast to build 3 views without design-system lock-in | Design Q&A |
| D8 | Backend-focused testing; no frontend tests in v0 | The business logic lives in the backend; right effort level for a personal app | Design Q&A |
| R1 | yfinance capability risk accepted; milestone 2 opens with a validation spike | User chose not to pre-verify; spike bounds the rework risk | Resolution loop |
| R2 | uv, not pip, for Python tooling | User directive | Resolution loop |
| R3 | No status field on transaction | Ledger stays a pure record of fills; v1 limit orders get their own table | Resolution loop |
| R4 | Ledger integrity checked by test-only assertion | Catches fill-logic bugs in CI at zero runtime cost | Resolution loop |
| R5 | Git commits per completed checklist task | User directive | Resolution loop |
| R6 | Persistent "prices delayed ~15 min" note on Dashboard and Trade pages | Fills at delayed prices shouldn't surprise the user | Resolution loop |
| R7 | Doc fixes: types/exceptions defined, reset atomicity, flow clarifications, TTL/pagination as settings, version pinning | Validator findings, all applied | Resolution loop |
| I1 | R1 spike passed on yfinance **1.4.1** (newer major than assumed at design time; pinned in uv.lock). All six range/interval combos, fast_info last_price/previous_close, and Search(symbol/shortname/exchange) confirmed. Unknown symbols: `fast_info` raises `KeyError`, `history()` returns an empty frame — `YFinanceProvider` maps those to `SymbolNotFound`. | Live verification, no spec changes needed | Task 2.1 |

## Out of scope / deferred

Do not "helpfully" add any of these in v0:

- Limit / stop / stop-limit orders (v1: own orders table with PENDING/FILLED/CANCELLED).
- Realized P&L (needs lot accounting or per-sale snapshots) — v1.
- Portfolio value history chart (needs periodic snapshots) — v1.
- Fractional shares (quantity becomes numeric everywhere) — v1.
- Prod frontend build (nginx static serving) — v1.
- Auth/multi-user; routes assume the single seeded account.
- Market-hours enforcement, commissions, dividends/splits, short selling, margin.
- Runtime ledger-integrity endpoint (test-only assertion is the v0 answer).
- Distributed/shared quote cache (single uvicorn worker is a hard constraint).
