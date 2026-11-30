import asyncio
from collections.abc import AsyncIterator, Coroutine
from contextlib import suppress

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.datastructures import FormData, UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import ClientDisconnect

from app.domain.errors import DomainError
from app.schemas.voice import Transcription, VoiceScope
from app.services.audio import MAX_AUDIO_BYTES, MAX_MULTIPART_BYTES, oversize
from app.services.sessions import invalid_capability
from app.services.voice import VoiceService


router = APIRouter(prefix="/api/v1/voice", tags=["voice"])
FIELDS = set(VoiceScope.model_fields)
MULTIPART_SCHEMA = {
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["audio", "purpose"],
        "properties": {
            "audio": {"type": "string", "format": "binary"},
            "purpose": {"type": "string", "enum": ["TEACHER_DRAFT", "STUDENT_VOICE_CHECK", "STUDENT_ANSWER"]},
            "language": {"type": "string", "enum": ["en", "hi", "ta", "hinglish", "tanglish"]},
            "code": {"type": "string"},
            "round_id": {"type": "string", "format": "uuid"},
            "assignment_id": {"type": "string", "format": "uuid", "description": "Required for assessment responses."},
        },
    }}}},
}


class MemoryMultipart(MultiPartParser):
    spool_max_size = MAX_MULTIPART_BYTES + 1

    def on_end(self) -> None:
        self.finished = True
        super().on_end()

    finished = False

    async def parse(self) -> FormData:
        form = await super().parse()
        if not self.finished:
            # An unfinished part is not in FormData yet, but it already has
            # an upload buffer. Starlette closes these on parser errors.
            for file in self._files_to_close_on_error:
                file.close()
            raise MultiPartException("Incomplete multipart body.")
        return form


async def bounded_stream(request: Request) -> AsyncIterator[bytes]:
    length = 0
    async for chunk in request.stream():
        length += len(chunk)
        if length > MAX_MULTIPART_BYTES:
            raise oversize()
        yield chunk


def bearer_token(value: str | None) -> str | None:
    if value is None:
        return None
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise invalid_capability()
    return token


async def parse_voice(
    request: Request, service: VoiceService, token: str | None,
) -> tuple[VoiceScope, bytes, str]:
    content_type = request.headers.get("content-type", "")
    if content_type.partition(";")[0].strip().lower() != "multipart/form-data":
        raise DomainError(422, "INVALID_MULTIPART", "Upload one audio file using multipart form data.")
    length = request.headers.get("content-length", "")
    if length.isdigit() and len(length) < 20 and int(length) > MAX_MULTIPART_BYTES:
        raise oversize()
    parser = MemoryMultipart(request.headers, bounded_stream(request), max_files=1, max_fields=5, max_part_size=512)
    try:
        async with asyncio.timeout(10):
            form = await parser.parse()
    except (MultiPartException, ClientDisconnect) as error:
        raise DomainError(422, "INVALID_MULTIPART", "The multipart audio upload was incomplete or invalid.") from error
    except TimeoutError as error:
        raise DomainError(408, "UPLOAD_TIMEOUT", "The audio upload timed out. Try again or use text.") from error

    try:
        items = form.multi_items()
        names = {name for name, _ in items}
        upload = form.get("audio")
        if len(names) != len(items) or not names <= FIELDS | {"audio"} or not isinstance(upload, UploadFile):
            raise DomainError(422, "INVALID_MULTIPART", "Upload exactly one audio file with a valid voice purpose.")
        try:
            scope = VoiceScope.model_validate({key: value for key, value in items if key != "audio"})
        except ValidationError as error:
            raise DomainError(422, "INVALID_VOICE_SCOPE", "The voice purpose or session scope is invalid.") from error
        await service.context(scope, token)
        if upload.size is not None and upload.size > MAX_AUDIO_BYTES:
            raise oversize()
        data = await upload.read(MAX_AUDIO_BYTES + 1)
        return scope, data, upload.content_type or ""
    finally:
        await form.close()


async def disconnect(request: Request) -> None:
    while (await request.receive())["type"] != "http.disconnect":
        pass


async def transcribe_until_disconnect(
    request: Request, operation: Coroutine[None, None, Transcription],
) -> Transcription:
    recording = asyncio.create_task(operation)
    disconnected = asyncio.create_task(disconnect(request))
    try:
        await asyncio.wait((recording, disconnected), return_when=asyncio.FIRST_COMPLETED)
        if disconnected.done():
            raise DomainError(499, "VOICE_CANCELLED", "The voice upload was cancelled.")
        return await recording
    finally:
        for task in (disconnected, recording):
            if not task.done():
                task.cancel()
        with suppress(asyncio.CancelledError):
            await disconnected
        if not recording.done() or recording.cancelled():
            with suppress(asyncio.CancelledError):
                await recording
        elif not recording.cancelled():
            recording.exception()


@router.post("/transcribe", openapi_extra=MULTIPART_SCHEMA, response_model_exclude_none=True)
async def transcribe(request: Request) -> Transcription:
    service: VoiceService = request.app.state.voice_service
    service.authorize_access(request.headers.get("origin", ""), request.headers.get("x-voice-invite", ""))
    token = bearer_token(request.headers.get("authorization"))
    with service.budget.slot():
        scope, data, mime = await parse_voice(request, service, token)
        return await transcribe_until_disconnect(request, service.transcribe(scope, token, data, mime))
