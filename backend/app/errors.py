"""Jednolite odpowiedzi błędów: {"detail": "...", "code": "...", "errors": [...]}."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        errors: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.errors = errors
        self.headers = headers


def not_found(what: str) -> AppError:
    return AppError(404, "not_found", f"Nie znaleziono: {what}")


def invalid(message: str, field: str | None = None) -> AppError:
    errors = [{"field": field, "message": message}] if field else None
    return AppError(422, "validation_error", message, errors=errors)


def _body(code: str, detail: str, errors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"detail": detail, "code": code}
    if errors:
        body["errors"] = errors
    return body


_PL_MESSAGES = {
    "missing": "Pole jest wymagane",
    "string_too_short": "Wartość jest za krótka",
    "string_too_long": "Wartość jest za długa",
    "int_parsing": "Wymagana liczba całkowita",
    "greater_than_equal": "Wartość jest za mała",
    "less_than_equal": "Wartość jest za duża",
    "too_long": "Za dużo elementów",
    "literal_error": "Niedozwolona wartość",
    "extra_forbidden": "Nieznane pole",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            _body(exc.code, exc.message, exc.errors), status_code=exc.status_code,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
            msg = err.get("msg", "")
            if msg.startswith("Value error, "):
                msg = msg.removeprefix("Value error, ")
            else:
                msg = _PL_MESSAGES.get(err.get("type", ""), msg)
            errors.append({"field": ".".join(loc) or None, "message": msg})
        return JSONResponse(
            _body("validation_error", "Niepoprawne dane wejściowe", errors), status_code=422
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Błąd żądania"
        if exc.status_code == 404 and detail == "Not Found":
            detail = "Nie znaleziono zasobu"
        if exc.status_code == 405:
            detail = "Metoda niedozwolona"
        return JSONResponse(
            _body("http_error", detail), status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )
