from array import array
from dataclasses import dataclass
from io import BytesIO

import av

from app.domain.errors import DomainError


MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_AUDIO_SECONDS = 20
MAX_MULTIPART_BYTES = MAX_AUDIO_BYTES + 32 * 1024
QUALITY_SAMPLE_RATE = 16_000
QUALITY_WINDOW = QUALITY_SAMPLE_RATE // 50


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


def check_signal(samples: array) -> None:
    if len(samples) < QUALITY_SAMPLE_RATE // 5:
        raise DomainError(422, "AUDIO_TOO_SHORT", "Record at least a short phrase before stopping.")
    if sum(abs(sample) >= 32_000 for sample in samples) > len(samples) * 0.35:
        raise DomainError(422, "AUDIO_CLIPPED", "The microphone signal is distorted. Move farther away or lower the input gain.")
    levels = sorted(
        sum(sample * sample for sample in samples[start:start + QUALITY_WINDOW]) / QUALITY_WINDOW
        for start in range(0, len(samples) - QUALITY_WINDOW + 1, QUALITY_WINDOW)
    )
    # A low percentile estimates background noise. Ratio and absolute floor
    # together reject steady noise and silence without identifying any words.
    floor = levels[len(levels) // 5]
    threshold = max(120 ** 2, floor * 2)
    if sum(level >= threshold for level in levels) < 4:
        raise DomainError(422, "AUDIO_NO_CLEAR_SPEECH", "No clear speech was detected. Check the selected microphone, move closer, or use text.")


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
            pcm = array("h")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=QUALITY_SAMPLE_RATE)
            for frame in container.decode(stream):
                if not 8_000 <= frame.sample_rate <= 96_000 or len(frame.layout.channels) > 2:
                    raise invalid_audio()
                duration += frame.samples / frame.sample_rate
                # Codecs may pad the final frame beyond the recorder timer.
                if duration > MAX_AUDIO_SECONDS + 0.25:
                    raise DomainError(422, "AUDIO_TOO_LONG", "Record at most 20 seconds of audio.")
                for converted in resampler.resample(frame):
                    pcm.frombytes(bytes(converted.planes[0])[:converted.samples * pcm.itemsize])
            if duration <= 0:
                raise invalid_audio()
            for converted in resampler.resample(None):
                pcm.frombytes(bytes(converted.planes[0])[:converted.samples * pcm.itemsize])
            check_signal(pcm)
    except (av.error.FFmpegError, ValueError, OSError) as error:
        raise invalid_audio() from error
    return Audio(data, media.mime_type, media.extension)
