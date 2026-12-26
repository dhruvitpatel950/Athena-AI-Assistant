from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.auth import CurrentUser
from app.services import costs

router = APIRouter(prefix="/api/v1")


class Costs(BaseModel):
    calls: int
    unknown_calls: int
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    paid_usd: float
    full_price_usd: float


class DayCosts(Costs):
    day: date


class CostReport(BaseModel):
    total: Costs
    days: list[DayCosts]


@router.get("/costs")
async def get_costs(user: CurrentUser) -> CostReport:
    return CostReport.model_validate(await costs.report(user.id))
