import logging
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.domain.errors import DomainError
from app.schemas.foundation import ApiError, ErrorDetail


logger = logging.getLogger(__name__)
REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
HTTP_ERRORS = {
    400: ("INVALID_INPUT", "The request is invalid."),
    404: ("NOT_FOUND", "This endpoint was not found."),
    405: ("METHOD_NOT_ALLOWED", "This method is not allowed."),
}


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ApiError(
        error=ErrorDetail(code=code, message=message, retryable=status in {429, 503, 504}),
        request_id=request.state.request_id,
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.middleware("http")
    async def identify_request(request: Request, call_next):
        supplied_id = request.headers.get("x-request-id", "")
        request.state.request_id = supplied_id if REQUEST_ID.fullmatch(supplied_id) else str(uuid4())

        try:
            response = await call_next(request)
        except Exception as error:
            logger.error(
                "Unhandled request error request_id=%s type=%s",
                request.state.request_id,
                type(error).__name__,
            )
            response = error_response(request, 500, "INTERNAL_ERROR", "The request failed.")

        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(OperationalError)
    async def database_error(request: Request, _error: OperationalError) -> JSONResponse:
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "The database is temporarily unavailable.")

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, error: DomainError) -> JSONResponse:
        return error_response(request, error.status, error.code, error.message, error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _error: RequestValidationError) -> JSONResponse:
        return error_response(
            request, 422, "VALIDATION_ERROR", "The request did not match the expected schema."
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code, message = HTTP_ERRORS.get(error.status_code, ("HTTP_ERROR", "The request failed."))
        return error_response(request, error.status_code, code, message, error.headers)
