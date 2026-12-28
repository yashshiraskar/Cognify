"""Google Gemini provider adapter isolated strictly behind LLMProvider.

Accounted for google-genai==3.12.0 (SDK 3.x):
- Defaults to Gemini Developer API `v1` (explicit model IDs only, never `*-latest`).
- Default HTTP transport is `httpx2` (not `httpx`).
- Automatic SDK retries are disabled via `HttpRetryOptions(attempts=1)`.
- `max_output_tokens` is REQUIRED on every call and caps thinking + final output tokens combined.
- `thoughts_token_count` is read into `TokenUsage.thinking_tokens` and billed at output rate.
"""

import time
from typing import Any

import httpx2
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.llm.base import (
    LLMAuthError,
    LLMError,
    LLMRequest,
    LLMResult,
    LLMTimeoutError,
    LLMTransientError,
)
from app.llm.rate_limiter import parse_retry_delay_seconds
from app.schemas.usage import TokenUsage

STRIPPED_SCHEMA_KEYWORDS: frozenset[str] = frozenset(
    {
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "title",
        "default",
        "propertyOrdering",
    }
)


def _dereference_json_schema(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            ref_name = str(node["$ref"]).rsplit("/", 1)[-1]
            resolved = _dereference_json_schema(defs[ref_name], defs)
            extras = {k: v for k, v in node.items() if k != "$ref"}
            if isinstance(resolved, dict) and extras:
                merged = dict(resolved)
                for key, value in extras.items():
                    merged[key] = _dereference_json_schema(value, defs)
                return merged
            return resolved
        return {
            key: _dereference_json_schema(value, defs)
            for key, value in node.items()
            if key != "$defs"
        }
    if isinstance(node, list):
        return [_dereference_json_schema(item, defs) for item in node]
    return node


def _strip_schema_constraints(node: Any) -> Any:
    if isinstance(node, dict):
        cleaned: dict[str, Any] = {}
        for key, value in node.items():
            if key in STRIPPED_SCHEMA_KEYWORDS:
                continue
            if key == "properties" and isinstance(value, dict):
                # Preserve actual model field names (e.g., `title` on StrategyOption).
                cleaned[key] = {
                    prop_name: _strip_schema_constraints(prop_schema)
                    for prop_name, prop_schema in value.items()
                }
            else:
                cleaned[key] = _strip_schema_constraints(value)
        return cleaned
    if isinstance(node, list):
        return [_strip_schema_constraints(item) for item in node]
    return node


def _normalize_nullable_anyof(node: Any) -> Any:
    """Convert Pydantic's `anyOf: [{type: X}, {type: null}]` into `nullable: true` cleanly
    while preserving multi-branch non-null unions verbatim."""
    if isinstance(node, dict):
        if "anyOf" in node and isinstance(node["anyOf"], list):
            branches = node["anyOf"]
            non_null = [
                b for b in branches if not (isinstance(b, dict) and b.get("type") == "null")
            ]
            has_null = len(non_null) < len(branches)
            if has_null and len(non_null) == 1 and isinstance(non_null[0], dict):
                merged = _normalize_nullable_anyof(non_null[0])
                for key, value in node.items():
                    if key != "anyOf":
                        merged[key] = _normalize_nullable_anyof(value)
                merged["nullable"] = True
                return merged
        return {
            key: {
                prop_name: _normalize_nullable_anyof(prop_schema)
                for prop_name, prop_schema in value.items()
            }
            if key == "properties" and isinstance(value, dict)
            else _normalize_nullable_anyof(value)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_normalize_nullable_anyof(item) for item in node]
    return node


def build_gemini_response_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Build a Gemini-compatible JSON Schema preserving structure without FSM-heavy bounds.

    Uses standard JSON Schema from Pydantic, inlines `$defs`, collapses nullable `anyOf`
    into `nullable: true`, and strips quantifier/bound/metadata keywords that inflate
    Gemini's serving grammar state count. Full Pydantic validation (`schema.model_validate`)
    remains authoritative after generation.
    """
    raw = schema.model_json_schema()
    defs = raw.get("$defs", {}) if isinstance(raw, dict) else {}
    inlined = _dereference_json_schema(raw, defs)
    stripped = _strip_schema_constraints(inlined)
    normalized: dict[str, Any] = _normalize_nullable_anyof(stripped)
    return normalized


def build_http_options(
    *, api_version: str = "v1", timeout_seconds: float = 90.0
) -> types.HttpOptions:
    """Build SDK 3.12.0 HttpOptions with automatic retries explicitly disabled."""
    return types.HttpOptions(
        api_version=api_version,
        timeout=int(timeout_seconds * 1000),
        retry_options=types.HttpRetryOptions(attempts=1),
    )


def build_generation_config(
    request: LLMRequest,
    schema: type[BaseModel],
    *,
    api_version: str = "v1",
) -> types.GenerateContentConfig:
    """Build GenerateContentConfig requiring explicit max_output_tokens and per-call timeout."""
    if not request.max_output_tokens or request.max_output_tokens <= 0:
        raise ValueError("max_output_tokens must be explicitly set to a positive integer.")
    if request.timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive.")
    return types.GenerateContentConfig(
        system_instruction=request.system_instruction,
        response_mime_type="application/json",
        response_json_schema=build_gemini_response_schema(schema),
        temperature=request.temperature,
        max_output_tokens=request.max_output_tokens,
        http_options=build_http_options(
            api_version=api_version,
            timeout_seconds=request.timeout_seconds,
        ),
    )


class GeminiProvider:
    """Replaceable Gemini Developer API adapter using google-genai==3.12.0."""

    def __init__(
        self,
        *,
        api_key: str,
        api_version: str = "v1",
        client: genai.Client | None = None,
    ) -> None:
        if not api_key and client is None:
            raise LLMAuthError("LLM_API_KEY is not configured for GeminiProvider.")
        self._api_version = api_version
        self._default_http_options = build_http_options(api_version=api_version)
        self._client = client or genai.Client(
            api_key=api_key,
            http_options=self._default_http_options,
        )

    @property
    def api_version(self) -> str:
        return self._api_version

    @property
    def http_options(self) -> types.HttpOptions:
        return self._default_http_options

    @property
    def auto_retries_disabled(self) -> bool:
        opts = self._default_http_options.retry_options
        return opts is not None and opts.attempts == 1

    async def generate_json(
        self,
        request: LLMRequest,
        schema: type[BaseModel],
    ) -> LLMResult:
        config = build_generation_config(request, schema, api_version=self._api_version)
        t0 = time.monotonic()
        try:
            response = await self._client.aio.models.generate_content(
                model=request.model,
                contents=request.prompt,
                config=config,
            )
        except httpx2.TimeoutException as exc:
            raise LLMTimeoutError(f"Gemini request timed out: {exc}") from exc
        except (httpx2.ConnectError, httpx2.NetworkError, httpx2.RemoteProtocolError) as exc:
            raise LLMTransientError(f"Gemini network error: {exc}") from exc
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code in (401, 403):
                raise LLMAuthError(f"Gemini auth error (HTTP {code}).") from exc
            if code == 429:
                retry_after = parse_retry_delay_seconds(exc)
                raise LLMTransientError(
                    "Gemini transient error (HTTP 429).",
                    code="llm_rate_limited",
                    retry_after_seconds=retry_after,
                ) from exc
            if isinstance(code, int) and 500 <= code < 600:
                raise LLMTransientError(f"Gemini transient error (HTTP {code}).") from exc
            raise LLMError(
                f"Gemini API error (HTTP {code}).",
                code=f"gemini_{code or 'error'}",
                retryable=False,
            ) from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        usage_meta = getattr(response, "usage_metadata", None)
        tokens = TokenUsage(
            input_tokens=int(getattr(usage_meta, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage_meta, "candidates_token_count", 0) or 0),
            thinking_tokens=int(getattr(usage_meta, "thoughts_token_count", 0) or 0),
        )
        candidates = getattr(response, "candidates", None) or []
        finish_reason = None
        if candidates:
            fr = getattr(candidates[0], "finish_reason", None)
            finish_reason = str(fr) if fr is not None else None

        return LLMResult(
            raw_text=response.text or "",
            tokens=tokens,
            latency_ms=latency_ms,
            model=request.model,
            finish_reason=finish_reason,
        )
