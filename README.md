# Paper Trading

Single-user paper trading app for US equities — simulated $100k cash account,
market orders filled at the latest fetched (delayed) price, portfolio P&L, and
transaction history. No real money.

- Spec: [SPEC.md](SPEC.md) · Design artifacts: [features/paper-trading-v0/](features/paper-trading-v0/)
- Stack: FastAPI + SQLAlchemy 2 (async) + PostgreSQL 16 · React + Vite + TypeScript · Docker Compose

## Run

```sh
docker compose up
```

(Compose stack lands in milestone 1 of the implementation checklist — this stub
is filled in as milestones complete.)

## Layout

```
backend/    FastAPI app (uv-managed)
frontend/   React SPA (Vite)
features/   design doc, spec, implementation checklist
```
