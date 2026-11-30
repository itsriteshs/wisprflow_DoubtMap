import httpx

from app.domain.errors import DomainError
from app.providers.groq import retry_delay
from app.providers.reasoning import Result


def new_gemini_client(key: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url="https://generativelanguage.googleapis.com/v1beta/",
                             headers={"x-goog-api-key": key}, follow_redirects=False, trust_env=False)


class GeminiReasoner:
    def __init__(self, client: httpx.AsyncClient, model: str):
        self.client = client
        self.model = model

    async def extract(self, schema: type[Result], instructions: str, context: str, *, max_tokens: int) -> Result:
        generation = {"responseMimeType": "application/json", "responseJsonSchema": schema.model_json_schema(),
                      "maxOutputTokens": max_tokens}
        if self.model in {"gemini-2.5-flash", "gemini-2.5-flash-lite"}:
            generation["thinkingConfig"] = {"thinkingBudget": 0}
        try:
            reply = await self.client.post(f"models/{self.model}:generateContent", json={
                "systemInstruction": {"parts": [{"text": instructions}]},
                "contents": [{"role": "user", "parts": [{"text": context}]}],
                "generationConfig": generation,
            }, timeout=None)
        except httpx.HTTPError as error:
            raise DomainError(503, "GEMINI_UNAVAILABLE", "Could not reach Gemini. Use a curated topic or retry.") from error
        if reply.status_code == 429:
            raise DomainError(429, "GEMINI_RATE_LIMIT", "Gemini is rate limited. Use a curated topic or retry.",
                              {"Retry-After": retry_delay(reply.headers.get("Retry-After", ""))})
        if reply.status_code in {401, 403, 404}:
            raise DomainError(503, "GEMINI_CONFIGURATION", "Gemini refused the configured key or model.")
        if not reply.is_success:
            raise DomainError(503, "GEMINI_UNAVAILABLE", "Gemini could not generate a draft. Use a curated topic or retry.")
        try:
            candidate = reply.json()["candidates"][0]
            if candidate["finishReason"] != "STOP":
                raise ValueError("Incomplete candidate.")
            content = "".join(part["text"] for part in candidate["content"]["parts"] if not part.get("thought"))
            return schema.model_validate_json(content, strict=True)
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise DomainError(502, "GEMINI_INVALID_OUTPUT", "Gemini returned an invalid draft. Review or retry.") from error
