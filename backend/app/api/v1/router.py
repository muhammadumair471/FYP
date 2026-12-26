from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    """Check API liveness without contacting PostgreSQL or other services."""
    return {"status": "ok"}
