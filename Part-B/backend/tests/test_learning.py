from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.database import engine
from app.main import app
from app.models.database import LearningRecord
from app.services.diagnosis_service import FakeMemoryService, memory_service

client = TestClient(app)
source = "/api/incidents/INC-017"
target = "/api/incidents/INC-101"
correction = dict(idempotency_key="correction-1", wrong_hypothesis="Database too small",
                  corrected_fact="Check retry fan-out at the payment dependency",
                  supporting_evidence=["Requests rose sixfold"], engineer_confidence="high",
                  supersedes=True)
resolution = dict(idempotency_key="resolution-1", action_taken="Apply retry budget",
                  root_cause="Retry fan-out", verification_evidence=["Volume normalized"],
                  outcome="succeeded", applicability_conditions=["Rising request volume"],
                  contradiction_conditions=["High lock waits"],
                  proposed_rule={"all": [{"field": "retry_attempts", "operator": "gt", "value": 5}]})


def setup_function():
    assert client.post("/api/demo/reset").is_success


def records():
    return client.get(source + "/learning-records").json()


def diagnose(path=target, mode="on"):
    return client.post(path + "/diagnoses", json={"mode": mode}).json()


def test_correction_and_resolution_affect_only_a_related_later_diagnosis():
    before = diagnose()
    off = diagnose(mode="off")["output"]
    assert client.post(source + "/corrections", json=correction).is_success
    after = diagnose()
    assert correction["corrected_fact"] in after["output"]["summary"]
    assert after["output"]["confidence"] == "low"
    assert diagnose(mode="off")["output"] == off
    for other in ("INC-023", "INC-029", "INC-102", "INC-017"):
        assert all(not fact["document_id"].startswith("incident:")
                   for fact in diagnose("/api/incidents/" + other)["memory_evidence"])
    saved = client.get(target + "/diagnoses/" + before["diagnosis_id"]).json()
    assert saved == before
    result = client.post(source + "/resolution", json=resolution).json()
    assert result["proposed_rule"]["status"] == "proposed"
    assert resolution["action_taken"] in diagnose()["output"]["recommended_actions"][0]["action"]
    facts = FakeMemoryService(persisted=True).list_memories("INC-017")
    assert len(facts) == 3 and "idempotency_key" not in facts[-1].text
    assert client.post("/api/demo/reset").is_success
    assert diagnose()["output"] == before["output"]


@pytest.mark.parametrize("status", ["failed", "pending"])
def test_recover_committed_intent_with_same_identity_and_time(monkeypatch, status):
    original = memory_service.retain
    attempts = []

    def fail(doc):
        attempts.append(doc)
        assert records()[0]["memory_status"] == "pending"
        raise RuntimeError("sensitive exception")

    monkeypatch.setattr(memory_service, "retain", fail)
    response = client.post(source + "/resolution", json=resolution)
    assert response.status_code == 503 and "sensitive" not in response.text
    record, = records()
    assert record["memory_status"] == "failed"
    assert len(memory_service.list_memories("INC-017")) == 1
    if status == "pending":
        with Session(engine) as session:
            row = session.get(LearningRecord, record["id"])
            row.memory_status = status
            session.commit()
    retry = f"/learning-records/{record['id']}/retry"
    assert client.post(target + retry).status_code == 404
    monkeypatch.setattr(memory_service, "retain", lambda doc: attempts.append(doc) or original(doc))
    result = client.post(source + retry).json()
    assert result["memory_status"] == "retained"
    assert result == client.post(source + "/resolution", json=resolution).json()
    assert result == client.post(source + retry).json()
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert result["hindsight_document_id"] == attempts[0].document_id
    assert len(records()) == 1


def test_conflicting_keys_and_invalid_evidence():
    url = source + "/corrections"
    assert client.post(url, json=dict(correction, supporting_evidence=[" "])).status_code == 422
    assert not records()
    assert client.post(url, json=correction).is_success
    assert client.post(url, json=dict(correction, supersedes=False)).status_code == 409
    assert client.post(target + "/corrections", json=correction).status_code == 409
    assert client.post(source + "/resolution", json=dict(
        resolution, idempotency_key=correction["idempotency_key"])).status_code == 409
    assert len(records()) == 1


def test_wrong_acknowledgement_never_marks_learned(monkeypatch):
    monkeypatch.setattr(memory_service, "retain", lambda doc: "another-document")
    assert client.post(source + "/corrections", json=correction).status_code == 503
    assert records()[0]["memory_status"] == "failed"
    assert correction["corrected_fact"] not in diagnose()["output"]["summary"]


@pytest.mark.parametrize("outcome", ["failed", "partial"])
def test_negative_outcomes_never_generate_a_proposal(outcome):
    result = client.post(source + "/resolution", json=dict(resolution, outcome=outcome)).json()
    assert result["proposed_rule"] is None
    assert resolution["action_taken"] in diagnose()["output"]["approaches_to_avoid"][-1]["approach"]


@pytest.mark.parametrize("path,body", [("/corrections", correction), ("/resolution", resolution)])
def test_concurrent_duplicate_clicks_retain_once(monkeypatch, path, body):
    spy = Mock(wraps=memory_service.retain)
    monkeypatch.setattr(memory_service, "retain", spy)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: client.post(source + path, json=body).json(), range(2)))
    assert results[0] == results[1] and results[0]["memory_status"] == "retained"
    assert spy.call_count == len(records()) == 1
