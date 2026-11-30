import argparse
import asyncio

from pydantic import BaseModel, ConfigDict, ValidationError

from app.core.config import settings
from app.domain.errors import DomainError
from app.providers.groq import new_client, request_groq


class StructuredResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ok: bool


async def check(structured: bool) -> int:
    key = settings.groq_api_key.get_secret_value().strip()
    print(f"Groq key configured: {'yes' if key else 'no'}")
    print(f"Application AI enabled: {'yes' if settings.ai_enabled else 'no'}")
    if not key:
        print("KEY_NOT_SET. Configure GROQ_API_KEY locally before checking models.")
        return 1
    try:
        async with new_client(key) as client, asyncio.timeout(min(25, settings.ai_timeout_seconds)):
            response = await request_groq(client, "GET", "models")
            models = {entry["id"] for entry in response.json()["data"] if entry.get("active", True)}
            speech = settings.groq_stt_model in models
            reasoning = settings.groq_llm_model in models
            print(f"Configured speech model listed: {'yes' if speech else 'no'}")
            print(f"Configured reasoning model listed: {'yes' if reasoning else 'no'}")
            if not speech or not reasoning:
                print("Check the configured GROQ_STT_MODEL and GROQ_LLM_MODEL names and account access.")
                return 1
            if structured and not settings.ai_enabled:
                print("Structured output check requires AI_ENABLED=true. No completion was requested.")
                return 1
            if structured:
                response = await request_groq(client, "POST", "chat/completions", json={
                    "model": settings.groq_llm_model,
                    "messages": [{"role": "user", "content": "Return the JSON object with ok set to true."}],
                    "max_completion_tokens": 128,
                    "response_format": {"type": "json_schema", "json_schema": {
                        "name": "provider_check", "strict": True, "schema": StructuredResult.model_json_schema(),
                    }},
                })
                body = response.json()["choices"][0]["message"]["content"]
                if not StructuredResult.model_validate_json(body).ok:
                    print("Structured output did not pass validation.")
                    return 1
                print("Structured output check passed.")
    except DomainError as error:
        print(f"{error.code}. {error.message}")
        if error.headers and "Retry-After" in error.headers:
            print(f"Retry in {error.headers['Retry-After']} seconds or later.")
        return 1
    except TimeoutError:
        print("PROVIDER_TIMEOUT. Try again later.")
        return 1
    except (ValidationError, KeyError, IndexError, ValueError, AttributeError, TypeError):
        print("PROVIDER_RESPONSE_INVALID. Groq returned an unexpected response.")
        return 1
    print("Model listing does not verify microphone transcription.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Groq configuration without disclosing credentials.")
    parser.add_argument("--structured", action="store_true", help="Also opt in to one small completion that may use quota.")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(check(args.structured)))


if __name__ == "__main__":
    main()
