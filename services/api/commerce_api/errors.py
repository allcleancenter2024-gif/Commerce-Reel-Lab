from typing import Any
from uuid import uuid4

from commerce_core.errors import DomainError as ApiError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException


def install_error_handlers(app: FastAPI) -> None:
    def response(request: Request, status: int, code: str, message: str, details: Any = None):
        request_id = getattr(request.state, "request_id", str(uuid4()))
        headers = {"WWW-Authenticate": "Bearer"} if status == 401 else {}
        return JSONResponse(
            status_code=status,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "request_id": request_id,
                    "details": details,
                }
            },
            headers=headers,
        )

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        return response(request, exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Never echo input values, which may contain credentials or private product data.
        details = [
            {"location": [str(part) for part in item["loc"]], "type": item["type"]}
            for item in exc.errors()
        ]
        return response(request, 422, "VALIDATION_ERROR", "Request validation failed", details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return response(request, exc.status_code, "HTTP_ERROR", "Request could not be handled")

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        return response(request, 503, "DATABASE_UNAVAILABLE", "Database request failed")
