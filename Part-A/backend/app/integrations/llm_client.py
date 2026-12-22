"""Groq diagnosis client.

No live call is made at import time. Live behavior is unverified until credentials
and a real Groq request are run outside the offline test suite.
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass
from typing import Any

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)
from pydantic import ValidationError

from app.contracts import DiagnosisOutput, ModelOutputInvalid, ModelUnavailable

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DiagnosisResponse:
    output: DiagnosisOutput
    model_id: str
    latency_ms: int
    response_mode: str


FAILURE_KINDS = {"ok", "truncated", "empty_content", "invalid_json", "schema_invalid", "api_rejected_response_format"}


def classify_response_details(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    finish_reason = getattr(choice, "finish_reason", None)
    content = getattr(getattr(choice, "message", None), "content", None)
    usage = getattr(response, "usage", None)
    usage_data = None
    if usage is not None:
        usage_data = {name: getattr(usage, name) for name in ("prompt_tokens", "completion_tokens", "total_tokens") if hasattr(usage, name)}
    result: dict[str, Any] = {"failure_kind": "ok", "finish_reason": finish_reason, "raw_output": content, "usage": usage_data}
    if finish_reason == "length":
        result["failure_kind"] = "truncated"
        return result
    if not content:
        result["failure_kind"] = "empty_content"
        return result
    try:
        parse_diagnosis_output(content, finish_reason=finish_reason)
    except ModelOutputInvalid as exc:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            result["failure_kind"] = "invalid_json"
            return result
        result["failure_kind"] = "schema_invalid"
        try:
            DiagnosisOutput.model_validate(parsed)
        except ValidationError as validation_error:
            result["validation_errors"] = [{"loc": list(error["loc"]), "type": error["type"]} for error in validation_error.errors()]
        return result
    return result


def classify_response(response: Any) -> tuple[str, str | None, str | None]:
    details = classify_response_details(response)
    return details["failure_kind"], details["finish_reason"], details["raw_output"]


def parse_diagnosis_output(content: str, *, finish_reason: str | None = None) -> DiagnosisOutput:
    if finish_reason == "length":
        raise ModelOutputInvalid("output truncated")
    try:
        return DiagnosisOutput.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
        raise ModelOutputInvalid("Groq response was not valid DiagnosisOutput JSON") from exc


def should_fallback_to_json_object(exc: Exception) -> bool:
    """Use the fallback only for API rejection of json_schema, not transport errors."""
    status = getattr(exc, "status_code", None)
    message = str(exc).lower()
    return status in {400, 422} and ("response_format" in message or "json_schema" in message or "structured" in message)


def map_groq_failure(exc: Exception) -> ModelUnavailable:
    """Map verified Groq transport/auth/status failures without exposing response data."""
    if isinstance(exc, (APIConnectionError, APITimeoutError, RateLimitError, AuthenticationError, APIStatusError)):
        return ModelUnavailable(f"Groq request failed: {type(exc).__name__}")
    return ModelUnavailable(f"Groq request failed: {type(exc).__name__}")


class GroqDiagnosisClient:
    def __init__(self, *, timeout: float = 30.0, max_retries: int = 2) -> None:
        api_key = os.environ.get("LLM_API_KEY")
        model = os.environ.get("LLM_MODEL")
        if not api_key or not model:
            raise ModelUnavailable("LLM_API_KEY and LLM_MODEL must be configured in the environment")
        self.model = model
        # Groq's SDK performs its own retries; max_retries is explicit and this class
        # adds no second network retry loop.
        self.client = Groq(api_key=api_key, timeout=timeout, max_retries=max_retries)

    def diagnose(self, prompt: str) -> DiagnosisResponse:
        started = time.perf_counter()
        response_mode = "json_schema"
        schema_format = {"type": "json_schema", "json_schema": {"name": "diagnosis_output", "schema": DiagnosisOutput.model_json_schema(), "strict": True}}
        try:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    # Unverified assumption: reasoning tokens count toward this output limit.
                    max_completion_tokens=4096,
                    response_format=schema_format,
                )
            except Exception as exc:
                if not should_fallback_to_json_object(exc):
                    raise
                response_mode = "json_object"
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt + "\nReturn valid JSON only."}],
                    temperature=0.1,
                    max_completion_tokens=4096,
                    response_format={"type": "json_object"},
                )
        except Exception as exc:
            raise map_groq_failure(exc) from exc
        finish_reason = getattr(response.choices[0], "finish_reason", None)
        content = response.choices[0].message.content
        output = parse_diagnosis_output(content or "", finish_reason=finish_reason)
        latency_ms = round((time.perf_counter() - started) * 1000)
        request_id = getattr(response, "_request_id", None)
        logger.info("groq diagnosis request_id=%s model=%s latency_ms=%s", request_id, self.model, latency_ms)
        return DiagnosisResponse(output=output, model_id=self.model, latency_ms=latency_ms, response_mode=response_mode)
