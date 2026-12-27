"""Offline only. Replace the provider before running the isolated Part A worker."""
import json
import subprocess
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from app.contracts import MemoryDocument, MemoryUnavailable
from app.main import app
from app.routes import demo, diagnosis, learning, memories
from app.services import live_hindsight as transport
from app.services.diagnosis_service import FakeDiagnosisService, build_memory, load_incidents
from app.services.hindsight_live_worker import SingleOperation

BANK = "scartissue-verify-" + "a" * 32
TARGET = next(i for i in load_incidents() if i.incident_id == "INC-101")
client = TestClient(app)


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("SCARTISSUE_APPROVED_BANK", BANK)
    monkeypatch.setenv("HINDSIGHT_API_URL", "https://offline.invalid")
    monkeypatch.setenv("HINDSIGHT_API_KEY", "synthetic-test-value")
    return build_memory("hindsight_live", approved_bank=BANK)


@pytest.mark.parametrize("bank", [None, "scar-tissue-demo", "scar-tissue-golden", "unrelated"])
def test_startup_and_shared_banks_cannot_select_transport(bank):
    with pytest.raises(ValueError):
        build_memory("hindsight_live", approved_bank=bank)


@pytest.mark.parametrize("key,value", [
    ("SCARTISSUE_APPROVED_BANK", "different"), ("HINDSIGHT_API_KEY", ""),
    ("HINDSIGHT_API_URL", "http://offline.invalid"),
])
def test_no_worker_without_valid_scope(monkeypatch, service, key, value):
    monkeypatch.setenv(key, value)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected worker"))
    with pytest.raises(MemoryUnavailable):
        service.recall(TARGET)
    with pytest.raises(MemoryUnavailable):
        service.reset()


def test_operation_limit():
    worker = SingleOperation(SimpleNamespace(list_memories=lambda: []))
    assert worker.list_memories() == []
    with pytest.raises(RuntimeError):
        worker.list_memories()
    with pytest.raises(RuntimeError):
        SingleOperation(None).delete_bank()


# Run inside Part A's interpreter with an audit hook before any SDK import.
STUB = """
import asyncio, sys, runpy
def guard(event, args):
    if event in {'socket.connect','socket.sendto','socket.getaddrinfo'}:
        raise PermissionError('network disabled')
with asyncio.Runner():
    sys.addaudithook(guard)
    import hindsight_client
    class Client:
        def __init__(self, url, key, timeout, max_attempts):
            assert url == 'https://offline.invalid' and timeout < 25 and max_attempts == 1
        def retain(self, bank, **kw):
            assert kw['retain_async'] is False and 'org:demo' in kw['tags']
            return dict(success=True, bank_id=bank)
        def recall(self, bank, **kw):
            assert kw['tags_match'] == 'all_strict' and kw['include_source_facts']
            assert 'retry_attempts_after=20' in kw['query']
            return dict(results=[dict(id='obs', type='observation', text='summary',
                         source_fact_ids=['fact-1'])], source_facts={'fact-1': self.fact()})
        def fact(self):
            return dict(id='fact-1', text='The larger pool failed.', type='world',
                        document_id='seed:INC-017:postmortem')
        def list_memories(self, bank, **kw):
            return dict(items=[self.fact()], total=1)
        def close(self):
            pass
    hindsight_client.Hindsight = Client
    runpy.run_path(sys.argv[1])['main']()
"""


def test_real_worker_with_network_disabled(monkeypatch, service):
    original = subprocess.run
    operations = []

    def offline(cmd, **kwargs):
        assert cmd[1:3] == ["-I", "-B"]
        assert "synthetic-test-value" not in str(cmd) + kwargs["input"]
        assert not {"LLM_API_KEY", "DATABASE_URL"} & kwargs["env"].keys()
        data = json.loads(kwargs["input"])
        operations.append(data["operation"])
        assert data["bank"] == BANK and "facts" not in data
        return original([*cmd[:-1], "-c", STUB, cmd[-1]], **kwargs)

    monkeypatch.setattr(subprocess, "run", offline)
    monkeypatch.setattr(diagnosis, "diagnosis_service", FakeDiagnosisService(service))
    monkeypatch.setattr(memories, "memory_service", service)
    monkeypatch.setattr(learning, "memory_service", service)
    assert client.post("/api/demo/reset").is_success
    result = client.post("/api/incidents/INC-101/diagnoses", json={"mode": "on"}).json()
    assert result["recalled_fact_ids"] == ["fact-1"]
    assert result["memory_evidence"][0]["text"] == "The larger pool failed."
    assert client.get("/api/memories?incident_id=INC-017").json() == result["memory_evidence"]
    response = client.post("/api/incidents/INC-017/resolution", json={
        "idempotency_key": "worker-verify-1", "outcome": "succeeded",
        "action_taken": "Disable retries", "root_cause": "Retry amplification",
        "verification_evidence": ["Connections normalized"],
    })
    assert response.json()["memory_status"] == "retained"
    monkeypatch.setattr(demo, "memory_service", service)
    assert client.post("/api/demo/reset").status_code == 409
    assert len(client.get("/api/incidents/INC-017/learning-records").json()) == 1
    assert operations == ["recall", "list", "retain"]


@pytest.mark.parametrize("bad", ["timeout", "exit", "malformed", "identity"])
def test_no_local_fallback_or_error_leak(monkeypatch, service, bad):
    def fail(*args, **kwargs):
        if bad == "timeout":
            raise subprocess.TimeoutExpired("private", 25)
        if bad == "exit":
            raise subprocess.CalledProcessError(1, "private")
        return SimpleNamespace(stdout="private" if bad == "malformed" else '"wrong-id"')

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(MemoryUnavailable, match="Hindsight") as error:
        service.retain(MemoryDocument(
            document_id="incident:INC-017:resolution:001", content="Verified synthetic outcome",
            timestamp="2026-01-01T00:00:00Z", tags=["org:demo"],
            metadata={"incident_id": "INC-017", "record_kind": "resolution"},
        ))
    assert "private" not in str(error.value)
