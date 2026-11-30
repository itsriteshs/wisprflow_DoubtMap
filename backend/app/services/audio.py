from dataclasses import dataclass
from io import BytesIO

import av

from app.domain.errors import DomainError


MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_AUDIO_SECONDS = 20
MAX_MULTIPART_BYTES = MAX_AUDIO_BYTES + 32 * 1024


@dataclass(frozen=True)
class Audio:
    data: bytes
    mime_type: str
    extension: str


@dataclass(frozen=True)
class Format:
    demuxer: str
    mime_type: str
    extension: str
    codecs: frozenset[str]
    accepted_types: frozenset[str]


WEBM = Format("webm", "audio/webm", "webm", frozenset({"opus", "vorbis"}), frozenset({"audio/webm", "video/webm"}))
MP4 = Format("mp4", "audio/mp4", "m4a", frozenset({"aac"}), frozenset({"audio/mp4", "audio/x-m4a", "video/mp4"}))
WAV = Format("wav", "audio/wav", "wav", frozenset({"pcm_s16le", "pcm_s24le", "pcm_f32le"}), frozenset({"audio/wav", "audio/wave", "audio/x-wav"}))


def oversize() -> DomainError:
    return DomainError(413, "AUDIO_TOO_LARGE", "Audio must be 5 MiB or smaller.")


def invalid_audio() -> DomainError:
    return DomainError(422, "INVALID_AUDIO", "Record a nonempty WebM, MP4 or WAV audio clip and try again.")


def identify(data: bytes) -> Format:
    if data.startswith(b"\x1a\x45\xdf\xa3") and b"\x42\x82\x84webm" in data[4:512]:
        return WEBM
    if data[4:8] == b"ftyp":
        return MP4
    if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
        return WAV
    raise invalid_audio()


def validate_audio(data: bytes, declared_type: str) -> Audio:
    if len(data) > MAX_AUDIO_BYTES:
        raise oversize()
    media = identify(data)
    mime = declared_type.partition(";")[0].strip().lower()
    if mime not in media.accepted_types:
        raise DomainError(422, "AUDIO_TYPE_MISMATCH", "The recording format does not match its media type. Record again.")

    try:
        # Parse only the identified local container. MP4 external references stay disabled.
        options = {"enable_drefs": "0"} if media is MP4 else {}
        with av.open(BytesIO(data), format=media.demuxer, options=options) as container:
            if len(container.streams) != 1 or len(container.streams.audio) != 1:
                raise invalid_audio()
            stream = container.streams.audio[0]
            if stream.codec_context.name not in media.codecs:
                raise invalid_audio()
            duration = 0.0
            for frame in container.decode(stream):
                if not 8_000 <= frame.sample_rate <= 96_000 or len(frame.layout.channels) > 2:
                    raise invalid_audio()
                duration += frame.samples / frame.sample_rate
                # Codecs may pad the final frame beyond the recorder timer.
                if duration > MAX_AUDIO_SECONDS + 0.25:
                    raise DomainError(422, "AUDIO_TOO_LONG", "Record at most 20 seconds of audio.")
            if duration <= 0:
                raise invalid_audio()
    except (av.error.FFmpegError, ValueError, OSError) as error:
        raise invalid_audio() from error
    return Audio(data, media.mime_type, media.extension)
