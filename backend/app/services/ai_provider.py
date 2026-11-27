"""AI provider abstraction.

Supports:
  - AI_PROVIDER=openai            (OpenAI official SDK, JSON-schema structured output)
  - AI_PROVIDER=openai-compatible (any OpenAI-compatible endpoint via AI_BASE_URL,
                                    e.g. Azure OpenAI gateways, Groq, Together, Ollama)
  - AI_PROVIDER=demo              (clearly-labelled deterministic demonstration mode;
                                    NOT presented as live AI output)

Structured output uses the OpenAI Responses/Chat JSON-schema mode
(``response_format`` with ``json_schema``) when the model supports it, and a
robust JSON-extraction fallback otherwise.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import settings

logger = logging.getLogger("storyverse.ai")

T = TypeVar("T", bound=BaseModel)


class AIProviderError(RuntimeError):
    """Raised when the AI call fails (network, auth, quota, timeout...)."""

    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.kind = kind  # auth|quota|timeout|network|invalid_response|error


@dataclass
class AIResult:
    data: Dict[str, Any]
    raw_text: str
    provider: str
    model: str
    duration_ms: int
    used_json_mode: bool = False
    parsed_via_fallback: bool = False


# ---------------------------------------------------------------------------
# JSON extraction fallback (for models without strict JSON mode)
# ---------------------------------------------------------------------------
def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Best-effort extraction of a JSON object from model text."""
    if not text:
        return None
    text = text.strip()
    # Direct parse
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except (json.JSONDecodeError, ValueError):
        pass
    # ```json fenced```
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict):
                return obj
        except (json.JSONDecodeError, ValueError):
            pass
    # First {...} balanced block
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    if isinstance(obj, dict):
                        return obj
                except (json.JSONDecodeError, ValueError):
                    return None
    return None


def build_json_schema(model_cls: Type[T]) -> Dict[str, Any]:
    """Convert a pydantic model into an OpenAI strict JSON schema."""
    schema = model_cls.model_json_schema()
    # Make every property required so strict mode is satisfied.
    schema["strict"] = True
    props = schema.get("properties", {})
    schema["required"] = list(props.keys())
    # additionalProperties must be false in strict mode
    schema["additionalProperties"] = False
    # Resolve simple $ref usage from nested pydantic models
    defs = schema.pop("$defs", None)
    if defs:
        schema["$defs"] = defs
    return schema


def _flatten_nullable(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Strict mode rejects type lists like ['string','null']; unwrap them."""
    if isinstance(schema, dict):
        if "type" in schema and isinstance(schema["type"], list):
            if "null" in schema["type"]:
                non_null = [t for t in schema["type"] if t != "null"]
                schema["type"] = non_null[0] if non_null else "string"
        for key in ("properties", "items", "$defs"):
            value = schema.get(key)
            if isinstance(value, dict):
                if key == "properties":
                    for v in value.values():
                        _flatten_nullable(v)
                elif key == "items":
                    _flatten_nullable(value)
                else:
                    for v in value.values():
                        _flatten_nullable(v)
        for key in ("anyOf", "oneOf"):
            if key in schema and isinstance(schema[key], list):
                for v in schema[key]:
                    _flatten_nullable(v)
    return schema


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------
class BaseProvider:
    name = "base"

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
        temperature: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> AIResult:
        raise NotImplementedError


class OpenAIProvider(BaseProvider):
    """Official OpenAI SDK; also used for any OpenAI-compatible endpoint."""

    name = "openai"

    def __init__(self) -> None:
        try:
            from openai import OpenAI  # noqa: PLC0415
        except ImportError as exc:  # pragma: no cover
            raise AIProviderError(
                "The 'openai' package is not installed. Run: pip install -r requirements.txt",
                kind="error",
            ) from exc

        kwargs: Dict[str, Any] = {
            "api_key": settings.AI_API_KEY or "missing-key",
            "timeout": settings.AI_TIMEOUT_SECONDS,
            "max_retries": 0,  # we handle retries ourselves (bounded)
        }
        if settings.AI_BASE_URL:
            kwargs["base_url"] = settings.AI_BASE_URL
        self._client = OpenAI(**kwargs)
        self.model = settings.AI_MODEL

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
        temperature: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> AIResult:
        temperature = settings.AI_TEMPERATURE if temperature is None else temperature
        retries = settings.AI_MAX_RETRIES if max_retries is None else max_retries
        schema = _flatten_nullable(build_json_schema(response_model))
        last_error: Optional[Exception] = None

        for attempt in range(retries + 1):
            started = time.time()
            try:
                try:
                    resp = self._client.chat.completions.create(
                        model=self.model,
                        temperature=temperature,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        response_format={"type": "json_schema", "json_schema": {
                            "name": response_model.__name__, "strict": True, "schema": schema
                        }},
                    )
                    used_json_mode = True
                except Exception as json_err:  # some models reject json_schema -> fallback
                    logger.debug("json_schema mode failed (%s); retrying plain", json_err)
                    resp = self._client.chat.completions.create(
                        model=self.model,
                        temperature=temperature,
                        messages=[
                            {"role": "system", "content": system_prompt + "\nRespond ONLY with a single JSON object matching the requested schema."},
                            {"role": "user", "content": user_prompt},
                        ],
                    )
                    used_json_mode = False

                raw = resp.choices[0].message.content or ""
                data = extract_json_object(raw)
                if data is None:
                    raise AIProviderError("Model did not return valid JSON.", kind="invalid_response")
                try:
                    response_model.model_validate(data)
                except ValidationError as ve:
                    raise AIProviderError(
                        f"Model JSON failed schema validation: {ve.errors()[:3]}", kind="invalid_response"
                    ) from ve
                return AIResult(
                    data=data, raw_text=raw, provider=self.name, model=self.model,
                    duration_ms=int((time.time() - started) * 1000),
                    used_json_mode=used_json_mode,
                )
            except AIProviderError as ape:
                last_error = ape
                if ape.kind == "invalid_response" and attempt < retries:
                    logger.warning("Attempt %d returned invalid JSON; retrying", attempt + 1)
                    continue
                self._translate_http_error(ape)
                raise
            except Exception as exc:  # SDK errors
                err = self._translate_exception(exc)
                last_error = err
                if attempt < retries and err.kind in {"timeout", "network"}:
                    continue
                raise err

        raise last_error or AIProviderError("AI call failed.", kind="error")

    @staticmethod
    def _translate_exception(exc: Exception) -> AIProviderError:
        text = str(exc).lower()
        status = getattr(exc, "status_code", None)
        if status == 401 or "unauthorized" in text or "invalid api key" in text or "api key" in text and "invalid" in text:
            return AIProviderError(
                "AI authentication failed (401). Check AI_API_KEY in backend/.env "
                "(get a key at https://platform.openai.com/api-keys).", kind="auth")
        if status == 429 or "rate limit" in text or "quota" in text or "insufficient" in text:
            return AIProviderError(
                "AI quota or rate limit exceeded (429). Check your plan/billing at "
                "https://platform.openai.com/account/usage.", kind="quota")
        if "timed out" in text or "timeout" in text:
            return AIProviderError("The AI request timed out. Try again.", kind="timeout")
        if "connection" in text or "network" in text:
            return AIProviderError("Could not reach the AI provider (network error).", kind="network")
        return AIProviderError(f"AI provider error: {exc}", kind="error")

    @staticmethod
    def _translate_http_error(err: AIProviderError) -> None:
        pass


class DemoProvider(BaseProvider):
    """Deterministic demonstration mode.

    Used when AI_PROVIDER=demo. The UI clearly labels this as a demo and the
    generated text is sample narrative, NOT live model output.
    """

    name = "demo"

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
        temperature: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> AIResult:
        from app.services.demo_content import demo_payload_for

        payload = demo_payload_for(response_model, user_prompt)
        try:
            response_model.model_validate(payload)
        except ValidationError as ve:  # pragma: no cover
            raise AIProviderError(f"Demo payload invalid: {ve}", kind="invalid_response")
        return AIResult(
            data=payload, raw_text=json.dumps(payload, ensure_ascii=False),
            provider=self.name, model="demo-model", duration_ms=1, used_json_mode=True,
        )


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------
_provider_instance: Optional[BaseProvider] = None


def get_provider() -> BaseProvider:
    """Return a provider instance based on configuration (cached)."""
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance

    provider = settings.AI_PROVIDER
    if provider == "local":
        from app.services.local_provider import LocalProvider  # noqa: PLC0415

        _provider_instance = LocalProvider()
    elif provider in {"openai", "openai-compatible", "azure-openai"}:
        _provider_instance = OpenAIProvider()
    else:  # demo / mock / empty
        _provider_instance = DemoProvider()
    return _provider_instance


def reset_provider_cache() -> None:
    global _provider_instance
    _provider_instance = None
