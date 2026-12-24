import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.contracts import CitationValidationFailed, MemoryUnavailable, ModelOutputInvalid, ModelUnavailable
from app.database import engine
from app.main import app
from app.models.database import DiagnosisRecord
from app.routes import diagnosis, evaluation

client = TestClient(app)
CURVE = "/api/eval/learning-curve"
DIAGNOSE = "/api/incidents/INC-101/diagnoses"


def test_curve_is_read_only_and_independent_of_demo():
    expected = json.loads(evaluation.REPORT.read_text(encoding="utf-8"))["learning_curve"]
    assert client.get(CURVE).json() == expected
    assert client.post(CURVE).status_code == 405
    for _ in range(2):
        assert client.post("/api/demo/reset").json() == {"status": "reset"}
        assert client.get(CURVE).json() == expected


def test_missing_or_corrupt_report(monkeypatch, tmp_path):
    path = tmp_path / "report.json"
    monkeypatch.setattr(evaluation, "REPORT", path)
    point = dict(incidents_learned=0, scenarios_passed=4, scenarios_tested=6)
    for data in [None, "{", "[]", "{}", *[
        json.dumps({"learning_curve": {"source": "offline_simulation", "points": [point, second]}})
        for second in [point, dict(point, incidents_learned=1, scenarios_passed=7),
                       dict(point, incidents_learned=True)]
    ]]:
        if data is not None:
            path.write_text(data)
        response = client.get(CURVE)
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "EVALUATION_UNAVAILABLE"


@pytest.mark.parametrize("failure,status,code", [
    (MemoryUnavailable, 503, "MEMORY_UNAVAILABLE"),
    (ModelUnavailable, 503, "MODEL_UNAVAILABLE"),
    (ModelOutputInvalid, 502, "MODEL_OUTPUT_INVALID"),
    (CitationValidationFailed, 502, "CITATION_VALIDATION_FAILED"),
    ("malformed", 502, "MODEL_OUTPUT_INVALID"),
    ("invalid", 502, "MODEL_OUTPUT_INVALID"),
    ("wrong_mode", 502, "MODEL_OUTPUT_INVALID"),
    ("unsupported", 502, "CITATION_VALIDATION_FAILED"),
    ("missing_facts", 502, "CITATION_VALIDATION_FAILED"),
])
def test_diagnosis_failure_is_safe_and_retryable(monkeypatch, failure, status, code):
    original = diagnosis.diagnosis_service.diagnose

    def fail(incident, mode):
        if isinstance(failure, type):
            raise failure("private diagnostic")
        if failure == "malformed":
            return {"output": "private diagnostic"}
        result = original(incident, mode)
        if failure == "invalid":
            result.validation_status = "validation_failed"
        elif failure == "wrong_mode":
            return original(incident, diagnosis.MemoryMode.off)
        elif failure == "unsupported":
            result.output.hypotheses[0].supporting_incident_ids.append("INC-999")
        else:
            result.memory_evidence.clear()
        return result

    client.post("/api/demo/reset")
    with monkeypatch.context() as patch:
        patch.setattr(diagnosis.diagnosis_service, "diagnose", fail)
        response = client.post(DIAGNOSE, json={"mode": "on"})
        assert response.status_code == status
        assert response.json()["detail"]["code"] == code
        assert response.json()["detail"]["retryable"]
        assert "private diagnostic" not in response.text
        with Session(engine) as session:
            assert session.exec(select(DiagnosisRecord)).first() is None
    assert client.post(DIAGNOSE, json={"mode": "on"}).status_code == 200


def test_context_includes_all_seeds_but_only_cites_relevant_sources(monkeypatch):
    def unexpected(*args):
        pytest.fail("selective recall should be bypassed")

    monkeypatch.setattr(diagnosis.diagnosis_service.memory, "recall", unexpected)
    result = client.post(DIAGNOSE, json={"mode": "full_context"}).json()
    assert set(result["source_incident_ids"]) == {"INC-017", "INC-024", "INC-023", "INC-029"}
    assert set(result["output"]["hypotheses"][0]["supporting_incident_ids"]) == {"INC-017", "INC-024"}
    assert result["memory_evidence"] == result["recalled_fact_ids"] == []
    assert client.post(DIAGNOSE, json={"mode": "off"}).json()["source_incident_ids"] == []
