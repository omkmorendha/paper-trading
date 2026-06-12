from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Transaction
from app.schemas import TransactionResponse, TransactionsPage

router = APIRouter()


@router.get("/transactions")
async def list_transactions(
    limit: int | None = Query(default=None, ge=1),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> TransactionsPage:
    settings = get_settings()
    if limit is None:
        limit = settings.pagination_default_limit
    if limit > settings.pagination_max_limit:
        raise HTTPException(
            status_code=422,
            detail=f"limit must be <= {settings.pagination_max_limit}",
        )

    total = (await session.execute(select(func.count(Transaction.id)))).scalar_one()
    items = (
        (
            await session.execute(
                select(Transaction)
                .order_by(Transaction.executed_at.desc(), Transaction.id.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return TransactionsPage(
        items=[TransactionResponse.model_validate(t) for t in items],
        total=total,
        limit=limit,
        offset=offset,
    )
