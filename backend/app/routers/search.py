from fastapi import APIRouter, Depends, Query

from app.deps import get_provider
from app.market_data import MarketDataProvider
from app.schemas import SymbolMatchResponse

router = APIRouter()


@router.get("/search")
async def search(
    q: str = Query(min_length=1, max_length=50),
    provider: MarketDataProvider = Depends(get_provider),
) -> list[SymbolMatchResponse]:
    matches = await provider.search(q)
    return [SymbolMatchResponse(**m._asdict()) for m in matches]
