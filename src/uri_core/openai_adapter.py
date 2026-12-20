"""OpenAI Responses API adapter for URI structured planning and agent design.

Credentials are read only from a server-side environment variable. This module
never logs request headers or API keys and has no client-side credential path.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ModelProviderError(RuntimeError):
    """Provider failure with an explicit retryability signal for safe routing."""
    def __init__(self, message: str, *, retryable: bool = False, provider_code: int | None = None):
        super().__init__(message)
        self.retryable = bool(retryable)
        self.provider_code = provider_code


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_no_redirect(request: Request, timeout: float):
    return build_opener(_NoRedirectHandler()).open(request, timeout=timeout)


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("model response contains duplicate JSON keys")
        result[key] = value
    return result


def _reject_nonfinite(value):
    raise ValueError(f"model response contains non-finite JSON number: {value}")


class OpenAIResponsesClient:
    """Callable structured-output adapter compatible with StructuredPlanner/Creator."""

    ENDPOINT = "https://api.openai.com/v1/responses"

    def __init__(
        self,
        *,
        model: str,
        api_key_env: str = "OPENAI_API_KEY",
        timeout_seconds: float = 45.0,
        max_response_bytes: int = 1024 * 1024,
        max_output_tokens: int = 4096,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be configured explicitly")
        if not isinstance(api_key_env, str) or not api_key_env.isidentifier():
            raise ValueError("api_key_env must be a valid environment variable name")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        for name, value in (("max_response_bytes", max_response_bytes),
                            ("max_output_tokens", max_output_tokens)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        self.model = model.strip()
        self.api_key_env = api_key_env
        self.timeout_seconds = float(timeout_seconds)
        self.max_response_bytes = max_response_bytes
        self.max_output_tokens = max_output_tokens

    def __call__(
        self, system_prompt: str, user_prompt: str, schema: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise ValueError("system_prompt must be a non-empty string")
        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise ValueError("user_prompt must be a non-empty string")
        if not isinstance(schema, Mapping) or schema.get("type") != "object":
            raise ValueError("schema must be a JSON Schema object")

        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise ModelProviderError(f"missing server-side credential: {self.api_key_env}")
        if any(char in api_key for char in "\r\n"):
            raise ModelProviderError("server-side credential has invalid header characters")
        payload = {
            "model": self.model,
            "instructions": system_prompt,
            "input": user_prompt,
            "max_output_tokens": self.max_output_tokens,
            "store": False,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "uri_structured_result",
                    "strict": True,
                    "schema": dict(schema),
                }
            },
        }
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(body) > 256 * 1024:
            raise ValueError("structured model request exceeds 256 KiB")
        request = Request(
            self.ENDPOINT,
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with _open_no_redirect(request, timeout=self.timeout_seconds) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            # Do not expose provider response bodies that might echo sensitive data.
            raise ModelProviderError(
                f"model provider HTTP error: {exc.code}",
                retryable=(exc.code == 429 or 500 <= exc.code <= 599),
                provider_code=exc.code,
            ) from None
        except (URLError, TimeoutError, OSError) as exc:
            raise ModelProviderError(
                f"model provider transport failure: {type(exc).__name__}", retryable=True
            ) from None
        if len(raw) > self.max_response_bytes:
            raise ModelProviderError("model provider response exceeded configured byte limit")
        try:
            response_data = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=_reject_duplicate_keys,
                parse_constant=_reject_nonfinite,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise ModelProviderError("model provider returned invalid JSON") from exc
        if not isinstance(response_data, dict):
            raise ModelProviderError("model provider response must be a JSON object")
        if response_data.get("status") != "completed":
            status = response_data.get("status", "unknown")
            raise ModelProviderError(f"model response was not completed: {status}")
        output = response_data.get("output")
        if not isinstance(output, list):
            raise ModelProviderError("model response has no output array")
        texts = []
        for item in output:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            for part in item.get("content", []):
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "refusal":
                    raise ModelProviderError("model refused the structured planning request")
                if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                    texts.append(part["text"])
        if len(texts) != 1:
            raise ModelProviderError("model response must contain exactly one structured output")
        try:
            result = json.loads(
                texts[0],
                object_pairs_hook=_reject_duplicate_keys,
                parse_constant=_reject_nonfinite,
            )
        except (json.JSONDecodeError, ValueError) as exc:
            raise ModelProviderError("model structured output was invalid JSON") from exc
        if not isinstance(result, dict):
            raise ModelProviderError("model structured output must be a JSON object")
        return result
