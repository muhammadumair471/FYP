from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.admin import router as admin_router
from app.ai.price_router import router as price_router
from app.ai.profit_router import router as optimization_router
from app.ai.return_router import router as return_router
from app.ai.router import router as matching_router
from app.auth.routes import router as auth_router
from app.bookings.router import router as booking_router
from app.database.session import check_database
from app.expenses.router import router as expense_router
from app.fleet.router import router as fleet_router
from app.loads.router import router as loads_router
from app.notifications import router as notification_router
from app.offers.router import router as offers_router
from app.onboarding.router import router as onboarding_router
from app.routing.router import router as routing_router
from app.trips.router import router as trip_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(admin_router)
router.include_router(notification_router)
router.include_router(onboarding_router)
router.include_router(fleet_router)
router.include_router(loads_router)
router.include_router(offers_router)
router.include_router(booking_router)
router.include_router(trip_router)
router.include_router(expense_router)
router.include_router(matching_router)
router.include_router(return_router)
router.include_router(optimization_router)
router.include_router(price_router)
router.include_router(routing_router)


@router.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    """Check API liveness without contacting PostgreSQL or other services."""
    return {"status": "ok"}


@router.get(
    "/health/db",
    tags=["Health"],
    responses={503: {"description": "Database unavailable"}},
)
def database_health(request: Request, response: Response) -> dict[str, str]:
    """Execute SELECT 1 with the runtime credentials. Expose no connection details."""
    response.headers["Cache-Control"] = "no-store"
    try:
        ready = check_database(request.app.state.settings.database_url)
    except (RuntimeError, ValueError, SQLAlchemyError):
        ready = False
    if not ready:
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}
