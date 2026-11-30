from typing import Protocol

from app.domain.errors import DomainError
from app.schemas.voice import Transcription
from app.services.audio import Audio


class SpeechProvider(Protocol):
    async def transcribe(
        self, audio: Audio, *, language: str | None, vocabulary: str, timeout: float,
    ) -> Transcription: ...


class DisabledSpeech:
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message

    async def transcribe(
        self, audio: Audio, *, language: str | None, vocabulary: str, timeout: float,
    ) -> Transcription:
        raise DomainError(503, self.code, self.message)
