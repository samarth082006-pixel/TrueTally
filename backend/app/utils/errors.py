"""One error shape everywhere: {"error": {"code", "message", "details"?}}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("truetally")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def not_found(what: str) -> ApiError:
    return ApiError(404, "not_found", f"{what} not found.")


def body(code: str, message: str, details=None) -> dict:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, e: ApiError):
        return JSONResponse(body(e.code, e.message), e.status)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException):
        return JSONResponse(body("http_error", str(e.detail)), e.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in x["loc"][1:]), "message": x["msg"]} for x in e.errors()]
        first = details[0] if details else {"field": "", "message": "Invalid request"}
        return JSONResponse(body("validation_error", f"{first['field']}: {first['message']}".strip(": "), details), 422)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, e: Exception):
        # Type and path only: messages can carry document contents.
        log.error("unhandled %s on %s", type(e).__name__, request.url.path)
        return JSONResponse(body("server_error", "Something went wrong on our side. Try again."), 500)
