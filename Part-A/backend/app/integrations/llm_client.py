"""Provider boundary. Only validated structured outputs reach the service."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any

from groq import Groq
from pydantic import ValidationError

from app.contracts import DiagnosisOutput, ModelOutputInvalid, ModelUnavailable
from app.prompts import DIAGNOSIS_SCHEMA


@dataclass(frozen=True)
class DiagnosisResponse:
    output: DiagnosisOutput
    model_id: str
    latency_ms: int
    response_mode: str


class InvalidCompletion(ModelOutputInvalid):
    def __init__(self, kind: str):
        self.kind = kind
        super().__init__("output truncated" if kind == "truncated" else kind)


def parse_diagnosis_output(content: str, *, finish_reason: str | None = None) -> DiagnosisOutput:
    if finish_reason == "length":
        raise InvalidCompletion("truncated")
    if not content or not content.strip():
        raise InvalidCompletion("empty_content")
    try:
        payload = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        raise InvalidCompletion("invalid_json") from None
    try:
        output = DiagnosisOutput.model_validate(payload, strict=True)
    except ValidationError:
        raise InvalidCompletion("schema_invalid") from None
    # Pydantic defaults/extra-field handling must not repair an incomplete answer.
    if payload != output.model_dump(mode="json") or not output.summary.strip():
        raise InvalidCompletion("schema_invalid")
    if any(action["requires_approval"] is not True for action in payload["recommended_actions"]):
        raise InvalidCompletion("schema_invalid")
    return output


def classify_response_details(response: Any) -> dict[str, Any]:
    choices = getattr(response, "choices", None)
    choice = choices[0] if choices else None
    finish = getattr(choice, "finish_reason", None)
    content = getattr(getattr(choice, "message", None), "content", None)
    usage = getattr(response, "usage", None)
    details = {
        "failure_kind": "ok", "finish_reason": finish, "raw_output": content,
        "usage": {k: getattr(usage, k, None) for k in
                  ("prompt_tokens", "completion_tokens", "total_tokens")} if usage else None,
    }
    try:
        parse_diagnosis_output(content or "", finish_reason=finish)
    except InvalidCompletion as exc:
        details["failure_kind"] = exc.kind
    return details


def classify_response(response: Any) -> tuple[str, str | None, str | None]:
    details = classify_response_details(response)
    return details["failure_kind"], details["finish_reason"], details["raw_output"]


def should_fallback_to_json_object(exc: Exception) -> bool:
    return getattr(exc, "status_code", None) in {400, 422} and any(
        word in str(exc).lower() for word in ("response_format", "json_schema", "structured output")
    )


def map_groq_failure(exc: Exception) -> ModelUnavailable:
    return ModelUnavailable(f"Groq request failed: {type(exc).__name__}")


class GroqDiagnosisClient:
    def __init__(self, *, timeout: float = 30.0, max_retries: int = 2,
                 model: str | None = None) -> None:
        api_key = os.environ.get("LLM_API_KEY")
        self.model = model or os.environ.get("LLM_MODEL")
        if not api_key or not self.model:
            raise ModelUnavailable("LLM_API_KEY and LLM_MODEL must be configured")
        self.client = Groq(api_key=api_key, timeout=timeout, max_retries=max_retries)
        self.response_mode = "json_schema"
        self.requests = 0

    def _request(self, prompt: str):
        fmt: dict[str, Any] = {"type": self.response_mode}
        if self.response_mode == "json_schema":
            fmt["json_schema"] = {
                "name": "diagnosis_output", "schema": DIAGNOSIS_SCHEMA, "strict": True,
            }
        self.requests += 1
        return self.client.chat.completions.create(
            model=self.model, messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_completion_tokens=4096, response_format=fmt,
        )

    def diagnose(self, prompt: str) -> DiagnosisResponse:
        started = time.perf_counter()
        try:
            try:
                response = self._request(prompt)
            except Exception as exc:
                if self.response_mode != "json_schema" or not should_fallback_to_json_object(exc):
                    raise
                # Remember a rejected capability for the rest of this model's run.
                self.response_mode = "json_object"
                response = self._request(prompt)
        except Exception as exc:
            raise map_groq_failure(exc) from exc
        if not response.choices:
            raise InvalidCompletion("empty_content")
        choice = response.choices[0]
        output = parse_diagnosis_output(choice.message.content or "", finish_reason=choice.finish_reason)
        return DiagnosisResponse(output, self.model, round((time.perf_counter() - started) * 1000),
                                 self.response_mode)


class FallbackDiagnosisClient:
    """Use once for ordinary diagnoses. Experiments always pin a single model."""

    def __init__(self, primary: GroqDiagnosisClient, fallback: GroqDiagnosisClient):
        if primary.model == fallback.model:
            raise ValueError("Fallback must be a different model")
        self.primary = primary
        self.fallback = fallback

    @classmethod
    def configured(cls):
        return cls(
            GroqDiagnosisClient(max_retries=0),
            GroqDiagnosisClient(model=os.environ.get("LLM_FALLBACK_MODEL", "qwen/qwen3-32b"),
                                max_retries=0),
        )

    def diagnose(self, prompt: str) -> DiagnosisResponse:
        try:
            return self.primary.diagnose(prompt)
        except ModelUnavailable as exc:
            status = getattr(exc.__cause__, "status_code", None)
            if status is not None and status < 500 and status not in {404, 408, 429}:
                raise
        except InvalidCompletion:
            # A schema-invalid answer never reaches the caller as a diagnosis.
            pass
        return self.fallback.diagnose(prompt)

    def close(self):
        self.primary.client.close()
        self.fallback.client.close()
