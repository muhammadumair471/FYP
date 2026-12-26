"""Sanitize uploads before persisting them in the same transaction as metadata."""

from hashlib import sha256
from io import BytesIO
from typing import Protocol
from uuid import uuid4

from fastapi import HTTPException, Request, UploadFile
from PIL import Image, ImageOps

MAX_BYTES = 5_000_000


MAX_REQUEST_BYTES = 1024 * 1024


class RequestLimit:
    """Bound API writes before parsing, including chunked requests."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {
            "POST",
            "PATCH",
            "PUT",
            "DELETE",
        }:
            return await self.app(scope, receive, send)
        upload = scope["method"] == "POST" and scope["path"].rstrip("/").endswith(
            ("/documents", "/images")
        )
        limit = MAX_BYTES + 16384 if upload else MAX_REQUEST_BYTES
        data = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if len(data) + len(message["body"]) > limit:
                from app.auth.errors import error

                return await error(413, detail=None if upload else "REQUEST_TOO_LARGE")(
                    scope, receive, send
                )
            data.extend(message["body"])
            if not message.get("more_body"):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(data), "more_body": False}

        return await self.app(scope, replay, send)


async def single_file(request: Request):
    form = await request.form()
    if len(form.multi_items()) != 1:
        raise HTTPException(422)


def clean(upload: UploadFile):
    raw = upload.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413)
    try:
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG")) as image:
            kind = image.format
            if (
                image.width * image.height > 12_000_000
                or getattr(image, "n_frames", 1) != 1
            ):
                raise HTTPException(413)
            mime = Image.MIME[kind]
            if upload.content_type != mime:
                raise HTTPException(415)
            image.load()
            pixels = ImageOps.exif_transpose(image).convert("RGB")
            pixels.info.clear()
            out = BytesIO()
            pixels.save(out, format=kind)
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        OverflowError,
    ) as exc:
        raise HTTPException(415) from exc
    content = out.getvalue()
    if len(content) > MAX_BYTES:
        raise HTTPException(413)
    return sha256(raw).hexdigest(), mime, content


class Storage(Protocol):
    def put(self, document, content: bytes) -> None: ...
    def read(self, document) -> bytes: ...
    def retire(self, document) -> None: ...


class DatabaseStorage:
    def put(self, document, content: bytes):
        document.object_key = uuid4().hex
        document.content = content

    def read(self, document):
        if document.status != "ready" or not document.content:
            raise HTTPException(404)
        return document.content

    def retire(self, document):
        document.content = None
