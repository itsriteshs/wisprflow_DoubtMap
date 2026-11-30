import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.domain.errors import DomainError
from app.providers.groq import request_groq


Result = TypeVar("Result", bound=BaseModel)
STRICT_MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "meta-models/muse-spark-open"}


class GroqReasoner:
    def __init__(self, client: httpx.AsyncClient, model: str) -> None:
        self.client = client
        self.model = model

    async def extract(self, schema: type[Result], instructions: str, context: str, *,
                      concise: bool = False, max_tokens: int | None = None) -> Result:
        shape = schema.model_json_schema()
        response_format: dict = {"type": "json_object"}
        if self.model in STRICT_MODELS:
            for item in [shape, *shape.get("$defs", {}).values()]:
                if item.get("type") == "object":
                    item["required"] = list(item.get("properties", {}))
                    for prop in item.get("properties", {}).values():
                        prop.pop("default", None)
            response_format = {"type": "json_schema", "json_schema": {
                "name": schema.__name__, "strict": True, "schema": shape,
            }}
        else:
            instructions += "\nReturn a JSON object matching this schema: " + json.dumps(shape)
        settings = {"reasoning_effort": "low", "include_reasoning": False} if concise and self.model.startswith("openai/gpt-oss-") else {}
        try:
            response = await request_groq(self.client, "POST", "chat/completions", json={
                "model": self.model,
                "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": context}],
                "max_completion_tokens": max_tokens or (1400 if concise else 1000),
                **settings,
                "response_format": response_format,
            })
        except DomainError as error:
            if error.code != "PROVIDER_REJECTED_INPUT":
                raise
            raise DomainError(503, "REASONING_RESPONSE_REJECTED", "The reasoning provider could not interpret the command. Retry, use basic commands, or edit the draft manually.") from error
        try:
            choice = response.json()["choices"][0]
            if choice["finish_reason"] == "length":
                raise DomainError(503, "PROVIDER_RESPONSE_TRUNCATED", "The reasoning response was incomplete.")
            if choice["finish_reason"] != "stop":
                raise ValueError("Incomplete output.")
            return schema.model_validate_json(choice["message"]["content"], strict=True)
        except (ValidationError, ValueError, KeyError, IndexError, TypeError) as error:
            raise DomainError(503, "PROVIDER_RESPONSE_INVALID", "The reasoning response could not be validated. Retry, use basic commands, or edit the draft manually.") from error
