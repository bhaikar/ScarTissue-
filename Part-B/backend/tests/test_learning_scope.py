"""Learning destinations and retry snapshots, with no provider connections."""
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

from app.database import engine, migrate_learning
from app.main import app
from app.models.database import LearningRecord
from app.routes import learning
from app.services import learning_service
from app.services.diagnosis_service import build_memory

client = TestClient(app)
source = "/api/incidents/INC-017"
timeline = source + "/learning-records"
request = dict(idempotency_key="destination-test", action_taken="Disable batch retries",
               outcome="succeeded", root_cause="Retry amplification",
               verification_evidence=["Connections dropped below 60 percent"])
bank = "scartissue-verify-" + "a" * 32


@pytest.fixture(autouse=True)
def clean():
    assert client.post("/api/demo/reset").is_success


def select_memory(monkeypatch, mode, target=None):
    service = build_memory(mode, approved_bank=target)
    monkeypatch.setattr(learning, "memory_service", service)
    # Every transport in these tests receives an in-process acknowledgement.
    service.retain = Mock(side_effect=lambda doc: doc.document_id)
    return service


def test_legacy_database_migration_is_repeatable(tmp_path):
    db = create_engine("sqlite:///" + (tmp_path / "legacy.db").as_posix())
    with db.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE learningrecord (id VARCHAR PRIMARY KEY, idempotency_key VARCHAR UNIQUE, "
            "memory_status VARCHAR, hindsight_document_id VARCHAR, content_json VARCHAR)"
        )
        conn.exec_driver_sql("INSERT INTO learningrecord VALUES ('abc','original','retained','doc','{}')")
    migrate_learning(db)
    migrate_learning(db)
    with db.connect() as conn:
        row = conn.exec_driver_sql("SELECT * FROM learningrecord").one()
        assert tuple(row) == ("abc", "original", "retained", "doc", "{}", "legacy_local", None, None)
    db.dispose()


@pytest.mark.parametrize("mode,origin", [("fake", None), ("hindsight_offline", None),
                                         ("hindsight_live", bank)])
def test_no_cross_destination_replay(monkeypatch, mode, origin):
    original = select_memory(monkeypatch, mode, origin)
    saved = client.post(source + "/resolution", json=request).json()
    assert saved["memory_provider"] == mode
    assert saved["memory_bank_id"] == original.scope[1]
    assert client.post(source + "/resolution", json=request).json() == saved
    assert original.retain.call_count == 1
    row, = client.get(timeline).json()
    assert "memory_document_json" not in row
    other = select_memory(monkeypatch, "hindsight_live", bank.replace("aaa", "bbb"))
    assert client.get(timeline).json() == []
    assert client.post(source + "/resolution", json=request).status_code == 409
    assert client.post(timeline + "/" + row["id"] + "/retry").status_code == 409
    other.retain.assert_not_called()
    if mode == "hindsight_live":
        local = select_memory(monkeypatch, "fake")
        assert len(local.list_memories("INC-017")) == 1
        assert client.get(timeline).json() == []


@pytest.mark.parametrize("status", ["pending", "failed"])
def test_retry_after_restart_preserves_exact_intent(monkeypatch, status):
    service = select_memory(monkeypatch, "hindsight_live", bank)
    service.retain.side_effect = TimeoutError("unknown remote outcome")
    assert client.post(source + "/resolution", json=request).status_code == 503
    first = service.retain.call_args.args[0]
    row, = client.get(timeline).json()
    assert row["memory_status"] == "failed" and row["hindsight_document_id"] is None
    assert row["memory_bank_id"] == bank
    with Session(engine) as session:
        record = session.get(LearningRecord, row["id"])
        record.memory_status = status
        session.add(record)
        session.commit()
    retry = timeline + "/" + row["id"] + "/retry"
    local = select_memory(monkeypatch, "fake")
    assert client.post(retry).status_code == 409
    local.retain.assert_not_called()
    restarted = select_memory(monkeypatch, "hindsight_live", bank)
    monkeypatch.setattr(learning_service, "document_for", lambda *a: pytest.fail("re-rendered"))
    saved = client.post(retry).json()
    assert saved["hindsight_document_id"] == first.document_id
    assert saved["memory_status"] == "retained"
    assert client.post(retry).json() == saved
    restarted.retain.assert_called_once_with(first)


def test_legacy_receipt_stays_local(monkeypatch):
    select_memory(monkeypatch, "fake")
    saved = client.post(source + "/resolution", json=request).json()
    with Session(engine) as session:
        record = session.get(LearningRecord, saved["learning_record_id"])
        record.memory_provider = "legacy_local"
        record.memory_document_json = None
        session.add(record)
        session.commit()
    assert client.get(timeline).json()[0]["memory_provider"] == "legacy_local"
    other = select_memory(monkeypatch, "hindsight_live", bank)
    assert client.get(timeline).json() == []
    assert client.post(source + "/resolution", json=request).status_code == 409
    other.retain.assert_not_called()
