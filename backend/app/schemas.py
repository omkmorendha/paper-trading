import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models import Side

SYMBOL_RE = re.compile(r"^[A-Z.\-]{1,10}$")


class QuoteResponse(BaseModel):
    symbol: str
    price: Decimal
    prev_close: Decimal
    change: Decimal
    change_pct: Decimal
    stale: bool
    fetched_at: datetime


class OHLCBarResponse(BaseModel):
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


class SymbolMatchResponse(BaseModel):
    symbol: str
    name: str
    exchange: str


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cash_balance: Decimal
    created_at: datetime


class TransactionsPage(BaseModel):
    items: list["TransactionResponse"]
    total: int
    limit: int
    offset: int


class PositionResponse(BaseModel):
    symbol: str
    quantity: int
    avg_cost: Decimal
    current_price: Decimal
    market_value: Decimal
    unrealized_pl: Decimal
    unrealized_pl_pct: Decimal


class PortfolioResponse(BaseModel):
    cash_balance: Decimal
    total_market_value: Decimal
    total_unrealized_pl: Decimal
    total_value: Decimal
    stale: bool
    positions: list[PositionResponse]


class OrderRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=10)
    side: Side
    quantity: int = Field(strict=True, gt=0)  # whole shares only


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    side: Side
    quantity: int
    price: Decimal
    total: Decimal
    executed_at: datetime
