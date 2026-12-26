from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import auth_db, current_user
from app.auth.schemas import Profile
from app.loads.schemas import Coordinates, Input
from app.models import Location
from app.routing.service import Estimate, unavailable

router = APIRouter(tags=["Road estimates"])


class CatalogPoint(Input):
    location_id: UUID


class RouteRequest(Input):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "origin": {"lat": 31.5, "lon": 74.3},
                    "destination": {"lat": 31.4, "lon": 73.1},
                    "geometry": True,
                }
            ]
        }
    )
    origin: Coordinates | CatalogPoint
    destination: Coordinates | CatalogPoint
    geometry: bool = Field(False, strict=True)


def catalog(db: Session, ids: set[UUID]) -> dict[UUID, Coordinates | None]:
    if not ids:
        return {}
    rows = db.execute(
        select(Location.id, Location.latitude, Location.longitude).where(
            Location.id.in_(ids), Location.status == "active"
        )
    )
    return {
        uid: Coordinates(lat=float(lat), lon=float(lon))
        if lat is not None and lon is not None
        else None
        for uid, lat, lon in rows
    }


@router.post("/routes/estimate")
def route_estimate(
    body: RouteRequest,
    request: Request,
    response: Response,
    user: Annotated[Profile, Depends(current_user)],
    db: Annotated[Session, Depends(auth_db)],
) -> Estimate:
    """Road distance in metres, duration in seconds and optional GeoJSON. No guessed fallback."""
    response.headers["Cache-Control"] = "private, no-store"
    stops = [body.origin, body.destination]
    if request.app.state.routing.config.public_osrm and not all(
        isinstance(p, CatalogPoint) for p in stops
    ):
        return unavailable("public_city_only")
    ids = {p.location_id for p in stops if isinstance(p, CatalogPoint)}
    locations = catalog(db, ids)
    db.rollback()
    if ids - locations.keys():
        raise HTTPException(404)
    if None in locations.values():
        return unavailable("missing_coordinates").model_copy(
            update={"city_level": True}
        )
    start, end = [
        locations[p.location_id] if isinstance(p, CatalogPoint) else p for p in stops
    ]
    result = request.app.state.routing.estimate(
        start, end, geometry=body.geometry, scope=str(user.id)
    )
    if result.retry_after_seconds:
        response.headers["Retry-After"] = str(result.retry_after_seconds)
    return result.model_copy(update={"city_level": bool(ids)})
