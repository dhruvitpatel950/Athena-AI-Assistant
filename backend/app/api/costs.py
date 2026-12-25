import logging
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.services import costs

logger = logging.getLogger(__name__)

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
async def get_costs() -> CostReport:
    try:
        return CostReport.model_validate(await costs.report())
    except SQLAlchemyError as error:
        logger.error("database not available error=%s", type(error).__name__)
        raise HTTPException(503, "The database is not available.") from None
