"""Provider configuration and in-process speech verification status."""

from app.core.config import Settings
from app.schemas.foundation import ProviderLimits, ProviderStatus
from app.services.voice import voice_access


def provider_status(settings: Settings, *, speech_verified: bool = False) -> ProviderStatus:
    limits = ProviderLimits(
        max_concurrent=settings.ai_max_concurrent,
        max_requests_per_minute=settings.ai_max_requests_per_minute,
        max_requests_per_day=settings.ai_max_requests_per_day,
        timeout_seconds=settings.ai_timeout_seconds,
    )
    if not settings.ai_enabled:
        return ProviderStatus(stt="DISABLED", reasoner="DISABLED", mode="KEYLESS", limits=limits)
    if not settings.groq_api_key.get_secret_value().strip():
        return ProviderStatus(
            stt="KEY_NOT_SET", reasoner="KEY_NOT_SET", mode="DEGRADED", limits=limits
        )
    stt = "AVAILABLE" if settings.groq_stt_model.strip() else "UNAVAILABLE"
    reasoner = "AVAILABLE" if settings.groq_llm_model.strip() else "UNAVAILABLE"
    return ProviderStatus(
        stt=stt,
        reasoner=reasoner,
        mode="FULL" if stt == reasoner == "AVAILABLE" else "DEGRADED",
        limits=limits,
        voice_access=voice_access(settings),
        stt_verified=speech_verified,
    )
