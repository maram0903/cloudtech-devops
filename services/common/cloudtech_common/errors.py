"""Format d'erreur uniforme pour toutes les API.

{
  "error": {"code": "NOT_FOUND", "message": "...", "details": {...}}
}
"""
import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("errors")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details


class NotFound(ApiError):
    def __init__(self, entity: str, entity_id: Any = None):
        msg = f"{entity} introuvable" + (f" (id={entity_id})" if entity_id is not None else "")
        super().__init__(404, "NOT_FOUND", msg)


class Conflict(ApiError):
    def __init__(self, message: str, details: Any = None):
        super().__init__(409, "CONFLICT", message, details)


class BadRequest(ApiError):
    def __init__(self, message: str, details: Any = None):
        super().__init__(400, "BAD_REQUEST", message, details)


class Unauthorized(ApiError):
    def __init__(self, message: str = "Authentification requise"):
        super().__init__(401, "UNAUTHORIZED", message)


class Forbidden(ApiError):
    def __init__(self, message: str = "Action non autorisée pour ce rôle"):
        super().__init__(403, "FORBIDDEN", message)


class DependencyUnavailable(ApiError):
    def __init__(self, service: str, details: Any = None):
        super().__init__(503, "DEPENDENCY_UNAVAILABLE", f"Le service {service} est indisponible", details)


def _body(code: str, message: str, details: Any = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


_HTTP_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
               405: "METHOD_NOT_ALLOWED", 409: "CONFLICT", 422: "VALIDATION_ERROR"}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=_body(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content=_body("VALIDATION_ERROR", "Données invalides", details))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("Erreur non gérée")
        return JSONResponse(status_code=500, content=_body("INTERNAL_ERROR", "Erreur interne du serveur"))
