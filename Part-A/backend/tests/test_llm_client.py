import json
import pytest
from groq import APIConnectionError, AuthenticationError, RateLimitError
from app.contracts import ModelOutputInvalid, ModelUnavailable
from app.integrations.llm_client import map_groq_failure, parse_diagnosis_output, should_fallback_to_json_object

def valid():
    return json.dumps({"summary":"x","confidence":"low","hypotheses":[],"recommended_actions":[],"approaches_to_avoid":[],"missing_evidence":[]})

def test_parse_valid_diagnosis():
    assert parse_diagnosis_output(valid()).confidence == "low"

def test_parse_invalid_maps_schema_error():
    with pytest.raises(ModelOutputInvalid): parse_diagnosis_output('{"confidence":"bad"}')

def test_truncation_is_distinct():
    with pytest.raises(ModelOutputInvalid, match="output truncated"):
        parse_diagnosis_output("{}", finish_reason="length")


def test_json_schema_fallback_only_for_format_rejection():
    schema_error = RuntimeError("response_format json_schema unsupported")
    schema_error.status_code = 400
    other_error = RuntimeError("connection failed")
    other_error.status_code = 500
    assert should_fallback_to_json_object(schema_error)
    assert not should_fallback_to_json_object(other_error)


def test_real_groq_transport_and_auth_errors_map_without_details():
    import httpx
    errors = [
        APIConnectionError(request=httpx.Request("POST", "https://example.invalid")),
        AuthenticationError("unauthorized", response=httpx.Response(401, request=httpx.Request("POST", "https://example.invalid")), body={"message": "secret"}),
        RateLimitError("limited", response=httpx.Response(429, request=httpx.Request("POST", "https://example.invalid")), body={"message": "secret"}),
    ]
    for error in errors:
        mapped = map_groq_failure(error)
        assert isinstance(mapped, ModelUnavailable)
        assert "secret" not in str(mapped)


def test_strict_schema_and_no_default_repairs():
    from app.prompts import DIAGNOSIS_SCHEMA
    for shape in [DIAGNOSIS_SCHEMA, *DIAGNOSIS_SCHEMA["$defs"].values()]:
        assert shape["additionalProperties"] is False
        assert set(shape["required"]) == set(shape["properties"])
    payload = json.loads(valid())
    for bad in [dict(payload, extra=True), dict(payload, hypotheses=[{"cause": "x"}]),
                dict(payload, recommended_actions=[{"action": "x", "reason": "y"}])]:
        with pytest.raises(ModelOutputInvalid, match="schema_invalid"):
            parse_diagnosis_output(json.dumps(bad))


def test_format_fallback_caches_capability_and_counts_requests(monkeypatch):
    from unittest.mock import Mock
    from app.integrations.llm_client import GroqDiagnosisClient
    monkeypatch.setenv("LLM_API_KEY", "offline-placeholder")
    sdk = Mock()
    monkeypatch.setattr("app.integrations.llm_client.Groq", lambda **kwargs: sdk)
    client = GroqDiagnosisClient(model="offline", max_retries=0)
    rejected = RuntimeError("unsupported response_format")
    rejected.status_code = 422
    response = Mock(choices=[Mock(finish_reason="stop", message=Mock(content=valid()))])
    sdk.chat.completions.create.side_effect = [rejected, response, response]
    for _ in range(2):
        assert client.diagnose("prompt").response_mode == "json_object"
    assert client.requests == 3
    assert [c.kwargs["response_format"]["type"] for c in sdk.chat.completions.create.call_args_list] == [
        "json_schema", "json_object", "json_object",
    ]
