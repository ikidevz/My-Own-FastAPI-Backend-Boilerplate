"""Replay runs only after authorization. Routes opt in with idempotent(permission_check)."""
import hashlib
import json
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request, Response
from starlette.concurrency import run_in_threadpool as thread

from app.core.errors import AppError

TTL = 86_400
NO_REPLAY = "x-no-replay"  # a route sets this when its response holds a secret

class Replay(Exception):
    def __init__(self, response: Response):
        self.response = response

def idempotent(allowed: Callable):
    async def check(request: Request, member: Annotated[Any, Depends(allowed)],
                    idempotency_key: Annotated[str | None, Header(max_length=200)] = None) -> None:
        if not idempotency_key:
            return
        scope = [member.user_id, member.tenant_id, request.url.path, idempotency_key]
        name = "idem:" + hashlib.sha256(json.dumps(scope).encode()).hexdigest()
        body = hashlib.sha256(await request.body()).hexdigest()
        store = request.app.state.redis
        if await thread(store.set, name, json.dumps({"body": body}), nx=True, ex=TTL):
            request.state.idempotency = (name, body)
            return
        saved = json.loads(await thread(store.get, name) or "{}")
        if saved.get("body") != body:
            raise AppError(422, "key_reused", "Key was used for another request")
        if "status" not in saved:
            raise AppError(409, "in_progress", "Request is still running")
        if saved["content"] is None:
            raise AppError(409, "already_done", "Succeeded before; the secret response was not kept")
        raise Replay(Response(saved["content"], saved["status"], media_type="application/json"))
    return check

def register_idempotency(app: FastAPI) -> None:
    @app.exception_handler(Replay)
    def replay(_: Request, e: Replay):
        return e.response

    @app.middleware("http")
    async def save(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            if reserved := getattr(request.state, "idempotency", None):
                await thread(request.app.state.redis.delete, reserved[0])
            raise
        reserved = getattr(request.state, "idempotency", None)
        if not reserved:
            if NO_REPLAY in response.headers:
                del response.headers[NO_REPLAY]  # internal marker, never sent out
            return response
        name, body = reserved
        store = request.app.state.redis
        if response.status_code >= 300:
            await thread(store.delete, name)
            return response
        content = b"".join([part async for part in response.body_iterator])
        headers = dict(response.headers)
        secret = headers.pop(NO_REPLAY, None)
        saved = {"body": body, "status": response.status_code,
                 "content": None if secret else content.decode()}
        await thread(store.set, name, json.dumps(saved), ex=TTL)
        return Response(content, response.status_code, headers)
