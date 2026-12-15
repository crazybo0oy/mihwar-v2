"""Application error types and handlers.

User-facing messages are Arabic and generic; technical details go to server logs only.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("mihwar")


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class NotFound(AppError):
    status_code = 404
    code = "not_found"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"


class Conflict(AppError):
    status_code = 409
    code = "conflict"


class TooManyRequests(AppError):
    status_code = 429
    code = "too_many_requests"


STATUS_MESSAGES = {
    400: "الطلب غير صالح.",
    401: "يلزم تسجيل الدخول.",
    403: "ليست لديك صلاحية لتنفيذ هذا الإجراء.",
    404: "العنصر المطلوب غير موجود.",
    405: "العملية غير مسموحة.",
    409: "تعارض في البيانات.",
    413: "حجم الطلب أكبر من المسموح.",
    422: "البيانات المدخلة غير صحيحة.",
    429: "عدد كبير من المحاولات، يرجى المحاولة لاحقا.",
}


def _body(code: str, message: str, details=None) -> dict:
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message))

    @app.exception_handler(StaleDataError)
    async def _stale(_: Request, exc: StaleDataError):
        return JSONResponse(
            status_code=409,
            content=_body("version_conflict", "تم تعديل هذا السجل من مستخدم آخر. يرجى تحديث الصفحة وإعادة المحاولة."),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            details.append({"field": ".".join(loc), "message": err.get("msg", "")})
        return JSONResponse(status_code=422, content=_body("validation_error", STATUS_MESSAGES[422], details))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        msg = STATUS_MESSAGES.get(exc.status_code, "حدث خطأ.")
        return JSONResponse(status_code=exc.status_code, content=_body("http_error", msg))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=_body("server_error", "حدث خطأ غير متوقع. يرجى المحاولة لاحقا."))
