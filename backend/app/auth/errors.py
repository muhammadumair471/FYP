"""Never echo request inputs, validation context or database exceptions."""

from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

MESSAGES = {
    400: ("INVALID_CURSOR", "Invalid or expired page cursor."),
    401: ("UNAUTHENTICATED", "Invalid or expired credentials."),
    403: ("FORBIDDEN", "Permission denied."),
    404: ("NOT_FOUND", "Resource unavailable."),
    409: ("CONFLICT", "The request conflicts with existing data or permissions."),
    413: ("FILE_TOO_LARGE", "Upload exceeds the allowed size."),
    415: ("UNSUPPORTED_MEDIA", "Unsupported media type."),
    422: (
        "VALIDATION_FAILED",
        "Check the supplied fields and required headers.",
    ),
    429: ("RATE_LIMITED", "Try again later."),
    503: ("UNAVAILABLE", "Service unavailable."),
}


def error(status: int, headers=None, detail=None):
    code, message = MESSAGES.get(status, ("REQUEST_FAILED", "Request failed."))
    if status == 409 and detail in ("LOAD_ALREADY_BOOKED", "OFFER_STALE"):
        code = detail
    extra = {"Cache-Control": "no-store", **(headers or {})}
    if status == 401:
        extra["WWW-Authenticate"] = "Bearer"
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": str(uuid4()),
                "fields": [],
            }
        },
        status_code=status,
        headers=extra,
    )


def install_handlers(app: FastAPI):
    @app.exception_handler(HTTPException)
    async def rejected(request: Request, exc: HTTPException):
        return error(exc.status_code, exc.headers, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return error(422)

    @app.exception_handler(SQLAlchemyError)
    async def unavailable(request: Request, exc: SQLAlchemyError):
        return error(503)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        path = request.url.path
        if (
            path in ("/api/v1/auth/register", "/api/v1/auth/login")
            and request.method == "POST"
            and request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            return error(415)
        response = await call_next(request)
        if path.startswith(
            (
                "/api/v1/auth/",
                "/api/v1/users/me",
                "/api/v1/companies",
                "/api/v1/locations",
                "/api/v1/loads",
                "/api/v1/offers",
                "/api/v1/bookings",
                "/api/v1/marketplace/",
                "/api/v1/vehicle-categories",
            )
        ):
            response.headers["Cache-Control"] = "no-store"
        return response
