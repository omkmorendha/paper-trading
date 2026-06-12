"""Ledger integrity assertion (R4): positions and cash must always be
derivable from the append-only transaction ledger. Every integration test
that trades calls this after its scenario."""

from decimal import Decimal

from sqlalchemy import select

from app.models import Account, Position, Side, Transaction

_PRICE_4DP = Decimal("0.0001")
SEED_CASH = Decimal("100000.00")


async def assert_ledger_integrity(session_factory, seed_cash: Decimal = SEED_CASH):
    async with session_factory() as session:
        account = (await session.execute(select(Account))).scalars().one()
        materialized = {
            p.symbol: p
            for p in (await session.execute(select(Position))).scalars().all()
        }
        txns = (
            (await session.execute(select(Transaction).order_by(Transaction.id)))
            .scalars()
            .all()
        )

    cash = seed_cash
    derived: dict[str, dict] = {}  # symbol -> {"quantity": int, "avg_cost": Decimal}
    for t in txns:
        if t.side is Side.BUY:
            cash -= t.total
            p = derived.setdefault(
                t.symbol, {"quantity": 0, "avg_cost": Decimal("0")}
            )
            new_quantity = p["quantity"] + t.quantity
            p["avg_cost"] = (
                (p["avg_cost"] * p["quantity"] + t.price * t.quantity) / new_quantity
            ).quantize(_PRICE_4DP)
            p["quantity"] = new_quantity
        else:
            cash += t.total
            p = derived[t.symbol]
            p["quantity"] -= t.quantity
            if p["quantity"] == 0:
                del derived[t.symbol]

    assert account.cash_balance == cash, (
        f"cash diverged from ledger: materialized={account.cash_balance} derived={cash}"
    )
    assert set(materialized) == set(derived), (
        f"position symbols diverged: materialized={set(materialized)} derived={set(derived)}"
    )
    for symbol, p in derived.items():
        m = materialized[symbol]
        assert m.quantity == p["quantity"], f"{symbol} quantity diverged"
        assert m.avg_cost == p["avg_cost"], f"{symbol} avg_cost diverged"
