"""Translate domain exceptions into ``{"detail": ...}`` HTTP responses."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domain.exceptions import DomainError, Unauthorized


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, Unauthorized) else None
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Keep FastAPI's structured list (frontend may show field errors) but
        # add a human readable Ukrainian summary as well.
        errors = exc.errors()
        fields = ", ".join(".".join(str(p) for p in e.get("loc", [])[1:]) or "body" for e in errors)
        return JSONResponse(
            status_code=422,
            content={"detail": f"Некоректні дані запиту: {fields}", "errors": jsonable(errors)},
        )


def jsonable(errors: list[dict]) -> list[dict]:
    result = []
    for e in errors:
        result.append({"loc": list(e.get("loc", [])), "msg": str(e.get("msg", "")), "type": e.get("type", "")})
    return result
