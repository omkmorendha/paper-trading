# Implementation Checklist: Paper Trading App v0

**Spec:** ./spec.md · **Status:** 23/23 complete ✓

**Commit discipline (R5):** `git commit` after every completed task below — no task is done
until it is committed. Backend Python tooling is **uv** throughout (R2).

## Milestone 1: Skeleton

- [x] 1.1 Initialize repo and scaffolding
      - Touches: `.gitignore`, `README.md` (stub), directory layout per spec Architecture
      - Done when: `git init` done, first commit exists, `git status` clean with backend/ and frontend/ dirs scaffolded
      - Spec: Architecture
      - Depends on: none
- [x] 1.2 Backend project setup with uv
      - Touches: `backend/pyproject.toml`, `backend/uv.lock`, `backend/app/config.py`, `backend/app/db.py`
      - Done when: `uv sync` succeeds; `config.py` exposes `DATABASE_URL`, `QUOTE_CACHE_TTL_SECONDS` (60), pagination limits (50/200) via pydantic-settings; async engine/session factory importable
      - Spec: Architecture (Config), Cross-cutting
      - Depends on: 1.1
- [x] 1.3 ORM models + initial Alembic migration
      - Touches: `backend/app/models.py`, `backend/alembic/`
      - Done when: `alembic upgrade head` against a local Postgres creates account, position (unique account+symbol, qty>0 check), transaction (side enum, qty>0 check, index on account_id+executed_at desc)
      - Spec: Data model
      - Depends on: 1.2
- [x] 1.4 Compose stack: db + backend, healthcheck, seed, /healthz
      - Touches: `docker-compose.yml`, `backend/Dockerfile` (uv sync), entrypoint, `backend/app/main.py`, health router
      - Done when: `docker compose up` starts db (pgdata volume, pg_isready healthcheck) then backend (waits on healthy; entrypoint runs `alembic upgrade head`; startup hook seeds account at $100,000.00 idempotently); `GET :8000/api/healthz` returns 200; account row survives `down`/`up` and is not double-seeded
      - Spec: Architecture, Key flows (Startup)
      - Depends on: 1.3
- [x] 1.5 Frontend scaffold + compose service
      - Touches: `frontend/` (Vite + React + TS via create-vite, Tailwind, TanStack Query installed), `frontend/Dockerfile`, compose frontend service
      - Done when: `docker compose up` serves a placeholder page at `http://localhost:5173`; `/api/healthz` reachable through the vite proxy
      - Spec: Architecture
      - Depends on: 1.4

## Milestone 2: Market data layer

- [x] 2.1 yfinance validation spike (R1 — do this FIRST)
      - Touches: throwaway script (e.g. `backend/scripts/spike_yfinance.py`), possibly spec.md + design.html corrections
      - Done when: against the pinned yfinance version, verified: (a) last price + previous close obtainable for a quote, (b) all six range/interval combos (1d/5m, 5d/30m, 1mo/1d, 6mo/1d, 1y/1d, 5y/1wk) return bars, (c) search/lookup returns symbol+name+exchange. Any failure → spec Interfaces table corrected and noted in the deviation log
      - Spec: Interfaces (range mapping), Decisions R1
      - Depends on: 1.2
- [x] 2.2 market_data.py core: types, ABC, cache, FakeProvider
      - Touches: `backend/app/market_data.py`, `backend/tests/`
      - Done when: `SymbolNotFound`/`ProviderUnavailable`, `Quote`/`OHLCBar`/`SymbolMatch`, `MarketDataProvider` ABC, `QuoteCache` (get/get_fresh/put, TTL from settings, expired entries retained), and `FakeProvider` exist; unit tests cover cache freshness/expiry semantics
      - Spec: Interfaces (MarketDataProvider), Data model (Quote cache)
      - Depends on: 1.2 (parallel-safe with 2.1)
- [x] 2.3 YFinanceProvider
      - Touches: `backend/app/market_data.py`
      - Done when: implements the ABC with every yfinance call in `asyncio.to_thread`, converts floats → Decimal (4 dp) at the boundary, raises the two domain exceptions appropriately; manual smoke against a real symbol works per the spike findings
      - Spec: Interfaces, Architecture (money rule)
      - Depends on: 2.1, 2.2
- [x] 2.4 Quotes, history, search routes + outage behavior
      - Touches: `backend/app/routers/quotes.py`, `search.py`, `backend/app/schemas.py`, exception handlers in `main.py`, integration tests
      - Done when: integration tests (httpx.AsyncClient, FakeProvider override, real Postgres) pass for: fresh quote with change/change_pct, 404 unknown symbol, stale-serve with `stale: true` when provider fails with primed-but-expired cache, 503 with empty cache, history happy path + 422 bad range, search results and silent-degrade 503; cache-hit criterion (≤1 provider call per symbol within TTL) asserted
      - Spec: Interfaces (REST API), Key flows (Quote serving & outage)
      - Depends on: 2.2 (2.3 for manual smoke only — tests use FakeProvider)

## Milestone 3: Order execution

- [x] 3.1 Order service with atomic fill + unit tests
      - Touches: `backend/app/services/orders.py`, `backend/tests/`
      - Done when: unit tests pass for: weighted avg cost across multiple buys (Decimal, 4 dp), partial sell leaves avg_cost unchanged, position row deleted at qty 0, insufficient funds/shares raise domain exceptions with **no state change**, fill inserts ledger row + updates cash/position in one transaction opened with `SELECT … FOR UPDATE` on the account row
      - Spec: Key flows (Order execution), Decisions D2/D5
      - Depends on: 1.3, 2.2
- [x] 3.2 POST /orders route + integration tests
      - Touches: `backend/app/routers/orders.py`, `schemas.py`, integration tests
      - Done when: integration tests pass for: BUY/SELL happy paths returning the 201 transaction with fill price, 422s (unknown symbol, non-positive/non-int quantity, insufficient funds, insufficient shares — each verified state-unchanged), 503 when provider down and cache stale/empty (order not placed), fresh-price rule (uses ≤60s cache, else live fetch)
      - Spec: Interfaces (POST /orders), Key flows (Order execution)
      - Depends on: 3.1, 2.4

## Milestone 4: Remaining API

- [x] 4.1 Ledger integrity test helper (R4)
      - Touches: `backend/tests/` (shared fixture/assertion)
      - Done when: a reusable assertion recomputes cash and positions from the transaction ledger and compares to materialized rows; wired into the milestone-3 integration tests and used by every trading scenario from here on
      - Spec: Cross-cutting (Testing), Decisions R4
      - Depends on: 3.2
- [x] 4.2 GET /portfolio
      - Touches: `backend/app/routers/portfolio.py`, `schemas.py`, integration tests
      - Done when: tests pass for: positions enriched with current price, market value, unrealized P&L $ and % (`(current − avg_cost) × qty`), portfolio totals (cash + market value), top-level `stale: true` when any quote is served expired, 503 only when a held symbol has no price and no cache, empty-portfolio shape
      - Spec: Interfaces (GET /portfolio)
      - Depends on: 3.2
- [x] 4.3 GET /transactions pagination
      - Touches: `backend/app/routers/transactions.py`, `schemas.py`, integration tests
      - Done when: tests pass for `{items, total, limit, offset}` newest-first ordering, default limit 50, max 200 enforced (422 above), 422 on negative params
      - Spec: Interfaces (GET /transactions)
      - Depends on: 3.2
- [x] 4.4 POST /account/reset
      - Touches: `backend/app/routers/account.py`, integration tests
      - Done when: tests pass: after trades, reset returns the fresh account; transactions and positions empty, cash exactly $100,000.00; the three deletes/update are one transaction (failure injection rolls back all)
      - Spec: Interfaces, Key flows (Account reset)
      - Depends on: 3.2

## Milestone 5: Frontend

- [x] 5.1 Typed API client + TanStack Query setup
      - Touches: `frontend/src/api/`
      - Done when: typed functions for every endpoint (Decimal fields typed as strings), QueryClient configured with 60s refetch for quotes/portfolio, mutation hook for orders invalidating portfolio+transactions, reset mutation invalidating everything
      - Spec: Interfaces, Architecture (frontend)
      - Depends on: 1.5; API shapes fixed by 2.4/3.2/4.2–4.4
- [x] 5.2 App shell + routing
      - Touches: `frontend/src/` (router, layout, nav)
      - Done when: routes `/`, `/trade/:symbol?`, `/history` render with shared nav; Tailwind styling applied
      - Spec: Architecture (frontend)
      - Depends on: 5.1
- [x] 5.3 Dashboard page
      - Touches: `frontend/src/pages/Dashboard.tsx`, `components/PositionsTable.tsx`
      - Done when: summary cards (total value, cash, total unrealized P&L) and positions table (symbol, qty, avg cost, current price, market value, P&L $/%) render from `GET /portfolio`; symbols link to `/trade/:symbol`; auto-refreshes on the 60s poll
      - Spec: Interfaces (GET /portfolio), SPEC.md §8
      - Depends on: 5.2
- [x] 5.4 Trade page: typeahead, chart, order form
      - Touches: `frontend/src/pages/Trade.tsx`, `components/PriceChart.tsx` (lightweight-charts wrapper), `components/OrderForm.tsx`, `components/SymbolSearch.tsx`
      - Done when: typeahead hits `GET /search` (silently empty on 503); quote panel shows price/change/change%; OHLC chart renders with all six range buttons; order form shows estimated cost/proceeds (display-only math), submits, and shows the fill confirmation or the server's rejection `detail`
      - Spec: Interfaces, Key flows (Order execution)
      - Depends on: 5.2
- [x] 5.5 History page
      - Touches: `frontend/src/pages/History.tsx`
      - Done when: paginated transaction table (newest first) with working next/prev driven by `{total, limit, offset}`
      - Spec: Interfaces (GET /transactions)
      - Depends on: 5.2

## Milestone 6: Polish

- [x] 6.1 Reset button + confirm guard
      - Touches: `frontend/src/pages/Dashboard.tsx`
      - Done when: dashboard button asks for confirmation before calling `POST /account/reset`; UI shows $100k / no positions / empty history afterward without a manual refresh
      - Spec: Key flows (Account reset), Decisions D3
      - Depends on: 5.3, 4.4
- [x] 6.2 Staleness + delay indicators, error/loading states
      - Touches: `frontend/src/` (badge component, toasts, loading/empty states)
      - Done when: `stale: true` renders a visible stale-data badge with `fetched_at`; persistent muted "prices delayed ~15 min" note on Dashboard and Trade (R6); API errors surface as toasts with the `detail` message; loading and empty states on all three pages
      - Spec: Key flows (outage), Decisions R6
      - Depends on: 5.3, 5.4, 5.5
- [x] 6.3 README + full acceptance pass
      - Touches: `README.md`
      - Done when: README documents `docker compose up` + reset + test commands; every SPEC.md §11 acceptance criterion manually verified against a clean checkout and checked off in the README or PR description
      - Spec: SPEC.md §11
      - Depends on: all previous

## Before merge

- [x] All "Done when" criteria verified
- [x] Full pytest suite green (unit + integration, ledger integrity assertions included) — 51 passed
- [x] `docker compose down && docker compose up` retains data (named volume)
- [x] Every task committed (R5); `git log` shows per-task history
- [x] All dependency versions pinned (`uv.lock`, `package.json`)

---
Last reviewed: 2026-06-12 — all 23 tasks + before-merge gates verified; SPEC.md §11 acceptance pass run against a clean stack.
