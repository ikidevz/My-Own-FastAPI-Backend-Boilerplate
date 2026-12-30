from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import request_id


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message

def error_response(status: int, code: str, message: str) -> JSONResponse:
    body = {"code": code, "message": message, "request_id": request_id.get()}
    return JSONResponse({"error": body}, status_code=status)

def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(_: Request, e: AppError):
        return error_response(e.status, e.code, e.message)

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, e: RequestValidationError):
        # Never echo the input back: it may hold a password.
        fields = ", ".join(".".join(map(str, x["loc"])) for x in e.errors())
        return error_response(422, "validation_error", f"Invalid: {fields}")

    @app.exception_handler(HTTPException)
    def http_error(_: Request, e: HTTPException):
        return error_response(e.status_code, "http_error", str(e.detail))
