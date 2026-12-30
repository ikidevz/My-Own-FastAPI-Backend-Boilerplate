"""Uploads as a raw byte stream. Off unless UPLOADS_ENABLED=true."""
import hashlib
import logging
import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.idempotency import idempotent
from app.features.files.storage import StorageError
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import Permission

log = logging.getLogger("files")
router = APIRouter(prefix="/files", tags=["files"])
write = require(Permission.FILES_WRITE)
Writer = Annotated[Principal, Depends(write)]
Reader = Annotated[Principal, Depends(require(Permission.FILES_READ))]
MAGIC = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff", "application/pdf": b"%PDF-"}

class FileCreated(BaseModel):
    id: str

def _key(tenant_id: str, file_id: str) -> str:
    # Hashed, so a tenant name can never steer the path.
    return f"{hashlib.sha256(tenant_id.encode()).hexdigest()}/{file_id}"

async def _call(operation, *args):
    try:
        return await run_in_threadpool(operation, *args)
    except StorageError as e:
        log.error("storage error: %s", e)
        raise AppError(503, "unavailable", "Storage unavailable") from None

@router.post("", status_code=201, dependencies=[Depends(idempotent(write))])
async def upload(request: Request, who: Writer) -> FileCreated:
    data = await request.body()
    magic = MAGIC.get(request.headers.get("content-type", ""))
    if not magic or not data.startswith(magic):
        raise AppError(415, "unsupported_type", "Send a PNG, JPEG or PDF with its Content-Type")
    if len(data) > get_settings().max_upload_bytes:
        raise AppError(413, "too_large", "File too large")
    name = uuid.uuid4().hex  # client filenames are never used
    await _call(request.app.state.storage.save, _key(who.tenant_id, name), data)
    return {"id": name}

@router.get("/{file_id}")
async def download(file_id: str, request: Request, who: Reader) -> Response:
    data = None
    if re.fullmatch(r"[0-9a-f]{32}", file_id):
        data = await _call(request.app.state.storage.read, _key(who.tenant_id, file_id))
    if data is None:
        raise AppError(404, "not_found", "No such file")
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{file_id}"'})
