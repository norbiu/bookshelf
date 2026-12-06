"""The common error envelope: {"error": {"code", "message", "details"}} with Romanian messages."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


_HTTP_MESSAGES: dict[int, tuple[str, str]] = {
    401: ("not_authenticated", "Trebuie să te autentifici."),
    403: ("forbidden", "Acțiunea nu este permisă."),
    404: ("not_found", "Resursa nu a fost găsită."),
    405: ("method_not_allowed", "Metoda nu este permisă."),
}


def _validation_message(err: dict[str, Any]) -> str:
    kind = err.get("type", "")
    ctx = err.get("ctx") or {}
    if kind == "value_error":
        # Custom validators raise ValueError with a Romanian message.
        return str(ctx.get("error", "Valoare invalidă."))
    messages = {
        "missing": "Câmpul este obligatoriu.",
        "string_too_short": "Valoarea este prea scurtă.",
        "string_too_long": f"Valoarea poate avea cel mult {ctx.get('max_length')} caractere.",
        "string_type": "Trebuie să fie un text.",
        "int_parsing": "Trebuie să fie un număr întreg.",
        "int_type": "Trebuie să fie un număr întreg.",
        "int_from_float": "Trebuie să fie un număr întreg.",
        "greater_than_equal": f"Valoarea trebuie să fie cel puțin {ctx.get('ge')}.",
        "less_than_equal": f"Valoarea trebuie să fie cel mult {ctx.get('le')}.",
        "bool_parsing": "Valoarea trebuie să fie true sau false.",
        "bool_type": "Valoarea trebuie să fie true sau false.",
        "uuid_parsing": "Identificator invalid.",
        "uuid_type": "Identificator invalid.",
        "extra_forbidden": "Câmp necunoscut.",
        "literal_error": "Valoare nepermisă.",
        "enum": "Valoare nepermisă.",
        "json_invalid": "Corpul cererii nu este JSON valid.",
        "model_attributes_type": "Format invalid.",
        "dict_type": "Format invalid.",
        "list_type": "Trebuie să fie o listă.",
    }
    return messages.get(kind, "Valoare invalidă.")


def validation_error(fields: list[dict[str, Any]]) -> ApiError:
    return ApiError(422, "validation_error", "Datele trimise nu sunt valide.", {"fields": fields})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message, exc.details),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "message": _validation_message(err),
            }
            for err in exc.errors()
        ]
        api_error = validation_error(fields)
        return JSONResponse(
            status_code=422,
            content=error_body(api_error.code, api_error.message, api_error.details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, message = _HTTP_MESSAGES.get(exc.status_code, ("http_error", "Cererea nu a reușit."))
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(code, message),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=error_body(
                "internal_error", "A apărut o eroare neașteptată. Încearcă din nou."
            ),
        )
