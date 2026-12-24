"""Exercise the actual Part A adapter and SDK without a server, API key or network."""
import subprocess
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.contracts import MemoryUnavailable
from app.main import app
from app.routes import demo, diagnosis, learning, memories
from app.services import offline_hindsight as bridge
from app.services.diagnosis_service import (
    FakeDiagnosisService, FakeMemoryService, build_memory, load_incidents,
)
from app.services.hindsight_worker import deny_network

client = TestClient(app)
SOURCE = "/api/incidents/INC-017"
TARGET = "/api/incidents/INC-101/diagnoses"
CORRECTION = {
    "idempotency_key": "offline-correction",
    "wrong_hypothesis": "Database pool too small",
    "corrected_fact": "Inspect payment retries before adding connections",
    "supporting_evidence": ["Payment volume rose sixfold"],
    "engineer_confidence": "high",
}
RESOLUTION = {
    "idempotency_key": "offline-resolution",
    "root_cause": "Payment retry fan-out",
    "action_taken": "Limit payment retries",
    "outcome": "succeeded",
    "verification_evidence": ["Request volume normalized"],
}


@pytest.fixture
def offline(monkeypatch):
    memory = build_memory("hindsight_offline")
    for route in (demo, learning, memories):
        monkeypatch.setattr(route, "memory_service", memory)
    monkeypatch.setattr(diagnosis, "diagnosis_service", FakeDiagnosisService(memory))
    assert client.post("/api/demo/reset").is_success
    return memory


def test_offline_defaults_and_network_guard():
    assert isinstance(build_memory("fake"), FakeMemoryService)
    for mode in ("live", "hindsight", "other"):
        with pytest.raises(ValueError):
            build_memory(mode)
    for event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        with pytest.raises(PermissionError):
            deny_network(event, ())


def test_recall_projection_excludes_raw_logs_and_outcomes():
    incident = next(i for i in load_incidents() if i.incident_id == "INC-101")
    data = bridge.recall_input(incident.model_copy(update={"confirmed_root_cause": "private"}))
    assert "logs" not in data and "confirmed_root_cause" not in data and "resolved_at" not in data
    assert data["metrics"]["retry_attempts_before"] == 3
    assert data["metrics"]["retry_attempts_after"] == 20
    assert data["deployment"]["change"] == incident.deployment.change_summary


def test_adapter_round_trip_and_restart(offline):
    before = client.post(TARGET, json={"mode": "on"}).json()
    assert set(before["source_incident_ids"]) == {"INC-017", "INC-024"}
    assert before["output"]["approaches_to_avoid"]
    receipt = client.post(SOURCE + "/corrections", json=CORRECTION).json()
    assert receipt["memory_status"] == "retained"
    assert client.post(SOURCE + "/corrections", json=CORRECTION).json() == receipt
    fix = client.post(SOURCE + "/resolution", json=RESOLUTION).json()
    assert fix["memory_status"] == "retained"
    ids = {receipt["hindsight_document_id"], fix["hindsight_document_id"]}
    facts = client.get("/api/memories?incident_id=INC-017").json()
    assert len(facts) == 3
    assert {f["document_id"] for f in facts} == ids | {"seed:INC-017:postmortem"}
    assert all(f["incident_id"] == "INC-017" for f in facts)
    after = client.post(TARGET, json={"mode": "on"}).json()
    assert CORRECTION["corrected_fact"] in after["output"]["summary"]
    assert RESOLUTION["action_taken"] in after["output"]["recommended_actions"][0]["action"]
    assert ids <= {f["document_id"] for f in after["memory_evidence"]}
    fresh = build_memory("hindsight_offline")
    assert {f.document_id for f in fresh.list_memories("INC-017")} == ids | {"seed:INC-017:postmortem"}
    assert client.post("/api/demo/reset").is_success
    assert len(fresh.list_memories("INC-017")) == 1


def test_empty_recall_is_success(offline):
    response = client.post("/api/incidents/INC-102/diagnoses", json={"mode": "on"})
    assert response.status_code == 200
    assert response.json()["memory_evidence"] == []
    assert response.json()["output"]["confidence"] == "low"


def test_worker_outage_and_saved_retry(offline, monkeypatch):
    attempts = []
    real = bridge.run_worker

    def unavailable(operation, **payload):
        attempts.append((operation, payload))
        raise MemoryUnavailable("private diagnostic")

    with monkeypatch.context() as patch:
        patch.setattr(bridge, "run_worker", unavailable)
        for mode in ("off", "full_context"):
            assert client.post(TARGET, json={"mode": mode}).is_success
        assert client.post("/api/demo/reset").is_success
        assert attempts == []
        for response in (client.post(TARGET, json={"mode": "on"}), client.get("/api/memories"),
                         client.post(SOURCE + "/resolution", json=RESOLUTION)):
            assert response.status_code == 503
            assert response.json()["detail"]["retryable"]
            assert "private diagnostic" not in response.text
    record, = client.get(SOURCE + "/learning-records").json()
    assert record["memory_status"] == "failed" and record["hindsight_document_id"] is None

    def retry(operation, **payload):
        assert (operation, payload) == attempts[-1]
        return real(operation, **payload)

    monkeypatch.setattr(bridge, "run_worker", retry)
    response = client.post(SOURCE + "/learning-records/" + record["id"] + "/retry")
    assert response.json()["hindsight_document_id"] == attempts[-1][1]["document"]["document_id"]


@pytest.mark.parametrize("output", ["not JSON", "null", "[{}]", "timeout", "wrong fact"])
def test_fail_closed_and_isolated(offline, monkeypatch, output):
    def run(command, **options):
        assert command[1:3] == ["-I", "-B"]
        assert not {"DATABASE_URL", "HINDSIGHT_API_KEY", "LLM_API_KEY", "HINDSIGHT_API_URL"} & options["env"].keys()
        assert options["timeout"] < 30
        if output == "timeout":
            raise subprocess.TimeoutExpired(command, options["timeout"])
        if output == "wrong fact":
            return SimpleNamespace(stdout='[{"fact_id":"id","text":"unknown","incident_id":"INC-999","document_id":"x"}]')
        return SimpleNamespace(stdout=output)

    monkeypatch.setattr(bridge.subprocess, "run", run)
    response = client.post(TARGET, json={"mode": "on"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MEMORY_UNAVAILABLE"


def test_wrong_retention_id_is_not_committed(offline, monkeypatch):
    monkeypatch.setattr(bridge, "run_worker", lambda *args, **kwargs: "wrong-id")
    assert client.post(SOURCE + "/corrections", json=CORRECTION).status_code == 503
    record, = client.get(SOURCE + "/learning-records").json()
    assert record["memory_status"] == "failed" and record["hindsight_document_id"] is None
