from unittest.mock import Mock

import pytest

from app.contracts import ModelUnavailable
from app.integrations.llm_client import FallbackDiagnosisClient, InvalidCompletion
from scripts.live_gate import plan
from scripts.model_comparison import run_model, rank_models


def test_custom_budget_and_duplicate_candidates():
    spec = plan("bake_off", 5, 0, "", models=["one"], samples=4)
    assert spec["groq_planned"] == 4
    assert spec["groq_max"] == 5
    with pytest.raises(ValueError):
        plan("bake_off", 20, 0, "", models=["one", "one"])


def test_samples_count_failures_and_rotate_the_same_prompts():
    client = Mock(model="one", response_mode="json_schema", requests=0)

    def answer(prompt):
        client.requests += 1
        if client.requests == 2:
            raise InvalidCompletion("truncated")

    client.diagnose.side_effect = answer
    report = run_model(client, 5, 0)
    assert report["valid_rate"] == 0.8 and report["requests"] == 5
    assert report["records"][1]["failure_kind"] == "truncated"
    prompts = [call.args[0] for call in client.diagnose.call_args_list]
    assert len(set(prompts)) == 4 and prompts[0] == prompts[4]
    assert all("HISTORY_off" in prompt for prompt in prompts)
    faster = dict(report, model_id="two", median_valid_ms=1)
    slower = dict(report, model_id="one", median_valid_ms=2)
    best = dict(report, model_id="three", valid_rate=1, schema_valid_rate=1, valid=5, median_valid_ms=5)
    assert rank_models([slower, faster, best, dict(best, attempts=1)]) == ["three", "two", "one"]


def test_permanent_error_stops_run_without_switching_models():
    client = Mock(model="one", response_mode="json_schema", requests=0)
    error = ModelUnavailable()
    error.__cause__ = RuntimeError()
    error.__cause__.status_code = 404
    client.diagnose.side_effect = error
    report = run_model(client, 20, 0)
    assert report["attempts"] == 1 and report["records"][0]["status"] == 404
    assert report["schema_valid_rate"] is None
    assert rank_models([report]) == []


def test_model_fallback_is_bounded_and_keeps_provider_identity():
    primary, backup = Mock(model="one"), Mock(model="two")
    client = FallbackDiagnosisClient(primary, backup)
    assert client.diagnose("input") is primary.diagnose.return_value
    backup.diagnose.assert_not_called()
    primary.diagnose.side_effect = InvalidCompletion("truncated")
    backup.diagnose.return_value.model_id = "two"
    assert client.diagnose("input").model_id == "two"
    backup.diagnose.assert_called_once_with("input")
    error = ModelUnavailable()
    error.__cause__ = RuntimeError()
    error.__cause__.status_code = 401
    primary.diagnose.side_effect = error
    with pytest.raises(ModelUnavailable):
        client.diagnose("input")
    assert backup.diagnose.call_count == 1
    error.__cause__.status_code = 503
    backup.diagnose.side_effect = InvalidCompletion("invalid_json")
    with pytest.raises(InvalidCompletion):
        client.diagnose("input")
    assert backup.diagnose.call_count == 2
