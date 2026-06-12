import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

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
