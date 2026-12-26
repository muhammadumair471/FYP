import logging
from datetime import UTC, datetime, timedelta
from pickle import UnpicklingError
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.pricing.runtime import load, predict
from app.auth.dependencies import auth_db, require_role
from app.fleet.schemas import Day, Kg
from app.loads.schemas import Input
from app.models import VehicleCategory
from app.onboarding.router import Retry
from app.routing.router import catalog

router = APIRouter(tags=["Indicative pricing"])
logger = logging.getLogger(__name__)


class PriceRequest(Input):
    pickup_id: UUID
    destination_id: UUID
    pickup_date: Day
    category_id: UUID
    weight_kg: Kg
    goods_type: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00-\x1f]+$")
    service: Literal["standard", "express", "special"] = "standard"

    @model_validator(mode="after")
    def route(self):
        if (
            self.pickup_id == self.destination_id
            or self.pickup_date < (datetime.now(UTC) + timedelta(hours=5)).date()
        ):
            raise ValueError(
                "Distinct cities and current or future pickup date required"
            )
        return self


class NoPrice(Input):
    status: Literal["unavailable"] = "unavailable"
    currency: Literal["PKR"] = "PKR"
    reason: Literal[
        "no_validated_model",
        "insufficient_data",
        "distance_unavailable",
        "artifact_error",
    ]


class Price(Input):
    status: Literal["estimated"]
    currency: Literal["PKR"]
    source: Literal["synthetic", "historical"]
    method: Literal["baseline", "forest"]
    model_version: str
    amount_pkr: str
    lower_pkr: str
    upper_pkr: str
    warnings: list[str]
    distance_km: float
    distance_source: Literal["manual", "osrm"]


@router.post(
    "/ai/price-estimate",
    dependencies=[Depends(require_role("customer", "transporter"))],
)
def estimate_price(
    body: PriceRequest,
    request: Request,
    response: Response,
    retry: Retry,
    db: Annotated[Session, Depends(auth_db)],
) -> Price | NoPrice:
    """Optional city-level estimate. No offers, bookings or private trip data used."""
    response.headers["Cache-Control"] = "private, no-store"
    cfg = request.app.state.settings
    a, b = body.pickup_id, body.destination_id
    points = catalog(db, {a, b})
    category = db.scalar(
        select(VehicleCategory.label).where(
            VehicleCategory.id == body.category_id, VehicleCategory.status == "active"
        )
    )
    db.rollback()
    if len(points) != 2 or not category:
        raise HTTPException(404)
    if cfg.price_source == "disabled" or not cfg.price_artifact or not cfg.price_sha256:
        return NoPrice(reason="no_validated_model")
    try:
        model = load(cfg.price_artifact, cfg.price_sha256, cfg.price_source)
    except (
        ImportError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        EOFError,
        UnpicklingError,
        AttributeError,
        IndexError,
    ) as exc:
        logger.error("Pricing artifact rejected (%s)", type(exc).__name__)
        return NoPrice(reason="artifact_error")
    km = next(
        (r.km for r in cfg.matching_routes if (r.origin, r.destination) == (a, b)), None
    )
    source = "manual"
    if not km and points[a] and points[b]:
        route = request.app.state.routing.estimate(
            points[a], points[b], scope="pricing-catalog"
        )
        if route.status == "available" and route.distance_m:
            km = route.distance_m / 1000
            source = "osrm"
    if not km:
        return NoPrice(reason="distance_unavailable")
    result = predict(
        model,
        cfg.price_method,
        km,
        body.weight_kg,
        category,
        body.goods_type,
        body.service,
        body.pickup_date,
    )
    if result["status"] == "unavailable":
        return NoPrice(**result)
    return Price(**result, distance_km=km, distance_source=source)
