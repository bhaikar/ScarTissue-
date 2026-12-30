"""Run Part A's actual diagnosis pipeline with network access blocked."""
import json
import subprocess
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.contracts import MemoryEvidence, MemoryUnavailable
from app.database import engine
from app.models.database import DiagnosisRecord
from app.routes import diagnosis
from app.services.diagnosis_service import build_memory
from app.services.groq_diagnosis import MODEL

URL = "/api/incidents/INC-101/diagnoses"

STUB = """
import sys, runpy, json, re
from types import SimpleNamespace as Obj

def block(event, args):
    if event in ('socket.connect', 'socket.sendto', 'socket.getaddrinfo'):
        raise PermissionError('offline')

sys.addaudithook(block)
import groq

class Client:
    def __init__(self, api_key, timeout, max_retries):
        assert api_key == 'dummy' and max_retries == 0
        self.chat = Obj(completions=self)

    def create(self, **kwargs):
        assert kwargs['model'] == 'openai/gpt-oss-120b'
        if sys.argv[3] == 'fallback':
            if kwargs['response_format']['type'] == 'json_schema':
                err = RuntimeError('response_format rejected')
                err.status_code = 400
                raise err
            assert kwargs['response_format']['type'] == 'json_object'
        else:
            assert kwargs['response_format']['type'] == 'json_schema'
        prompt = kwargs['messages'][0]['content']
        current, history = [json.loads(x) for x in re.findall(r'<DATA [^>]+>(.*?)</DATA>', prompt, re.S)]
        assert 'connection acquisition' in current['logs']
        assert current['metrics']['retry_attempts_after'] == 20
        assert any('8000' in item for item in current['symptoms'])
        assert 'confirmed_root_cause' not in current
        assert len(history) == int(sys.argv[2])
        case = sys.argv[3]
        if case == 'outage':
            raise RuntimeError('private error')
        ids = ['INC-017'] if history else []
        if case == 'self':
            ids = ['INC-101']
        data = dict(summary='INC-998' if case == 'unknown' else 'Check retry volume → saturation',
                    confidence='medium', recommended_actions=[], approaches_to_avoid=[],
                    missing_evidence=[], hypotheses=[dict(cause='Retries', current_evidence=[],
                    supporting_incident_ids=ids, contradicting_evidence=[])])
        content = '{}' if case == 'bad' else json.dumps(data)
        return Obj(choices=[Obj(message=Obj(content=content), finish_reason='stop')])

    def close(self):
        pass

groq.Groq = Client
runpy.run_path(sys.argv[1], run_name='__main__')
"""


@pytest.fixture
def trial(monkeypatch):
    memory = build_memory("hindsight_live", approved_bank="scartissue-verify-" + "a" * 32)
    transport = Mock()
    monkeypatch.setattr(memory, "_request", transport)
    transport.return_value = [MemoryEvidence(
        fact_id="fact-1", incident_id="INC-017", document_id="incident:INC-017:resolution:123",
        text="Retry amplification saturated the database.", type="world",
    ).model_dump(mode="json")]
    app = diagnosis.create_verification_app(memory, approved_model=MODEL)
    monkeypatch.setenv("SCARTISSUE_APPROVED_MODEL", MODEL)
    monkeypatch.setenv("LLM_API_KEY", "dummy")
    monkeypatch.setenv("HINDSIGHT_API_KEY", "excluded")
    original = subprocess.run
    client = TestClient(app)

    def submit(mode="on", case="ok"):
        def offline(cmd, **kwargs):
            assert cmd[1:3] == ["-I", "-B"]
            assert not {"HINDSIGHT_API_KEY", "DATABASE_URL"} & kwargs["env"].keys()
            assert "dummy" not in str(cmd) + kwargs["input"]
            size = {"on": "1", "off": "0", "full_context": "9"}[mode]
            return original([*cmd[:-1], "-c", STUB, cmd[-1], size, case], **kwargs)

        monkeypatch.setattr(subprocess, "run", offline)
        return client.post(URL, json={"mode": mode})

    return submit, transport, client


@pytest.mark.parametrize("mode", ["off", "on", "full_context"])
def test_mode_and_persisted_sources(trial, mode):
    submit, transport, client = trial
    response = submit(mode)
    assert response.status_code == 200, response.text
    data = response.json()
    assert chr(0x2192) in data["output"]["summary"]
    assert data["mode"] == mode and data["model_id"] == MODEL
    assert transport.call_count == int(mode == "on")
    assert data["recalled_fact_ids"] == (["fact-1"] if mode == "on" else [])
    assert len(data["source_incident_ids"]) == {"on": 1, "off": 0, "full_context": 9}[mode]
    assert client.get(URL + "/" + data["diagnosis_id"]).json() == data


@pytest.mark.parametrize("case,status,code", [
    ("unknown", 502, "CITATION_VALIDATION_FAILED"),
    ("self", 502, "CITATION_VALIDATION_FAILED"),
    ("bad", 502, "MODEL_OUTPUT_INVALID"),
    ("outage", 503, "MODEL_UNAVAILABLE"),
    ("memory", 503, "MEMORY_UNAVAILABLE"),
    ("disabled", 503, "MODEL_UNAVAILABLE"),
])
def test_reject_before_persistence(trial, monkeypatch, case, status, code):
    submit, transport, _ = trial
    if case == "memory":
        transport.side_effect = MemoryUnavailable()
    if case == "disabled":
        monkeypatch.delenv("SCARTISSUE_APPROVED_MODEL")
    with Session(engine) as session:
        before = session.exec(select(DiagnosisRecord.id)).all()
        response = submit(case=case)
        assert response.status_code == status and response.json()["detail"]["code"] == code
        assert "private" not in response.text
        assert session.exec(select(DiagnosisRecord.id)).all() == before
    if case == "disabled":
        transport.assert_not_called()


def test_comparison_round_trip(monkeypatch, tmp_path):
    import verify_hindsight as verifier
    from sqlmodel import create_engine
    from app.services.live_hindsight import LiveHindsightMemory

    ledger = tmp_path / "groq.jsonl"
    ledger.touch()
    monkeypatch.setenv("SCARTISSUE_GROQ_JOURNAL", str(ledger))
    monkeypatch.setenv("SCARTISSUE_APPROVED_MODEL", MODEL)
    monkeypatch.setenv("LLM_API_KEY", "dummy")
    original = subprocess.run

    def offline(cmd, **kwargs):
        mode = json.loads(kwargs["input"])["mode"]
        size = {"on": "1", "off": "0", "full_context": "9"}[mode]
        return original([*cmd[:-1], "-c", STUB, cmd[-1], size, "fallback"], **kwargs)

    monkeypatch.setattr(subprocess, "run", offline)
    doc = "incident:INC-017:resolution:123"
    fact = dict(fact_id="source", document_id=doc, incident_id="INC-017",
                text="Retry amplification saturated the database.", type="world")
    monkeypatch.setattr(LiveHindsightMemory, "_request", lambda *a, **kw: [fact])
    db = create_engine("sqlite:///" + (tmp_path / "comparison.db").as_posix())
    with (tmp_path / "journal").open("w+") as stream:
        journal = verifier.Journal(stream)
        memory = verifier.MeasuredMemory("scartissue-verify-" + "a" * 32, journal)
        verifier.compare_modes(memory, db, journal, doc, {"source"})
        stream.seek(0)
        rows = [json.loads(line) for line in stream]
        assert [row["mode"] for row in rows if row["event"] == "diagnosis_saved"] == [
            "off", "on", "full_context"]
        assert journal.calls == 1
    db.dispose()
    calls = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert [row["event"] for row in calls] == ["started", "failed", "started", "returned"] * 3
    assert [row["attempt"] for row in calls[::2]] == list(range(1, 7))
    from app.services.groq_diagnosis import GroqDiagnosisService
    from app.services.diagnosis_service import load_incidents
    from app.contracts import MemoryMode, ModelUnavailable
    service = GroqDiagnosisService(memory, approved_model=MODEL)
    target = next(i for i in load_incidents() if i.incident_id == "INC-101")
    with pytest.raises(ModelUnavailable):
        service.diagnose(target, MemoryMode.off)
    assert len(ledger.read_text().splitlines()) == 12
