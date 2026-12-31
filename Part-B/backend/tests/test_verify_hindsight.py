"""Network-free rehearsal of the standalone verification and cleanup boundaries."""
import json
import os
import sys

import httpx
import pytest
from sqlmodel import SQLModel, create_engine

import verify_hindsight as run
from app.contracts import MemoryUnavailable


@pytest.fixture
def trial(monkeypatch, tmp_path):
    path = tmp_path / "attempts.jsonl"
    db = create_engine("sqlite:///" + (tmp_path / "fixture.db").as_posix())
    SQLModel.metadata.create_all(db)
    calls = []
    banks = {}
    document = {}
    state = {}

    def events():
        return [json.loads(line) for line in path.read_text().splitlines()]

    def check(operation):
        calls.append(operation)
        entry = events()[-1]
        assert entry["event"] == "started" and entry["attempts"] == len(calls)

    def admin(request):
        check(request.method)
        bank = request.url.params.get("q") or request.url.path.split("/")[-1]
        assert bank.startswith("scartissue-verify-")
        if request.method == "GET":
            if state.get("collision"):
                banks[bank] = "previous"
            rows = [dict(bank_id=k, name=v) for k, v in banks.items()]
            return httpx.Response(200, json=dict(banks=rows, total=len(rows)))
        if request.method == "PUT":
            banks[bank] = json.loads(request.content)["name"]
            if state.get("unrelated"):
                banks[bank] = "another-owner"
            if state.get("lost"):
                raise httpx.ReadTimeout("private message")
            return httpx.Response(200, json=dict(bank_id=bank, name=banks[bank]))
        assert request.method == "DELETE"
        if not state.get("stale"):
            del banks[bank]
        return httpx.Response(200, json={"success": True})

    def send(self, operation, **payload):
        check(operation)
        assert self.bank_id == os.environ["SCARTISSUE_APPROVED_BANK"]
        if operation == "retain":
            if state.get("outage"):
                raise MemoryUnavailable("private message")
            document.update(payload["document"])
            return document["document_id"]
        if not document:
            return []
        fact = "different" if state.get("mismatch") and operation == "recall" else "source"
        return [dict(fact_id=fact, incident_id=document["metadata"]["incident_id"], document_id=document["document_id"],
                     type="world", text="private message")]

    monkeypatch.setattr(run.LiveHindsightMemory, "_request", send)

    def execute(correction=False, **options):
        state.update(options)
        with httpx.Client(transport=httpx.MockTransport(admin), base_url="https://test.invalid") as client:
            with path.open("x") as stream:
                run.verify(client, run.Journal(stream), db, correction=correction)

    yield execute, calls, banks, events
    assert "private message" not in path.read_text()
    db.dispose()


def test_full_rehearsal(trial):
    execute, calls, banks, events = trial
    execute()
    assert calls == ["GET", "PUT", "recall", "retain", "list", "recall", "DELETE", "GET"]
    assert not banks and events()[-1]["event"] == "absent"
    assert any(e.get("shared") == 1 for e in events())


@pytest.mark.parametrize("failure", ["lost", "outage", "mismatch"])
def test_failure_still_cleans_owned_bank(trial, failure):
    execute, calls, banks, events = trial
    with pytest.raises((httpx.ReadTimeout, MemoryUnavailable, run.VerificationError)):
        execute(**{failure: True})
    assert calls[-2:] == ["DELETE", "GET"] and not banks
    assert events()[-1]["event"] == "absent"


@pytest.mark.parametrize("options", [dict(collision=True), dict(lost=True, unrelated=True)])
def test_never_delete_an_unowned_bank(trial, options):
    execute, calls, banks, _ = trial
    with pytest.raises((httpx.ReadTimeout, run.VerificationError)):
        execute(**options)
    assert banks and "DELETE" not in calls
    if options.get("collision"):
        assert calls == ["GET"]


def test_deleted_bank_must_be_absent(trial):
    execute, _, banks, events = trial
    with pytest.raises(run.VerificationError, match="still present"):
        execute(stale=True)
    assert banks and events()[-1]["event"] != "absent"


def test_reserved_budget_and_hard_stop(tmp_path):
    with (tmp_path / "calls").open("x") as stream:
        journal = run.Journal(stream)
        for _ in range(7):
            journal.call("test", lambda: None)
        with pytest.raises(run.VerificationError):
            journal.call("extra", lambda: pytest.fail("cleanup budget used"))
        for _ in range(3):
            journal.call("cleanup", lambda: None, cleanup=True)
        with pytest.raises(run.VerificationError):
            journal.call("extra", lambda: pytest.fail("cap exceeded"), cleanup=True)


def test_preview_and_incomplete_flags_never_run(monkeypatch):
    monkeypatch.setattr(run, "verify", lambda *args: pytest.fail("unexpected live run"))
    monkeypatch.setattr(sys, "argv", ["verify_hindsight"])
    assert run.main() == 0
    monkeypatch.setattr(sys, "argv", ["verify_hindsight", "--live"])
    with pytest.raises(SystemExit):
        run.main()


@pytest.mark.parametrize("baseline,cite,mismatch", [
    ("Retry storm", True, False), ("Lock waits", True, False),
    ("Retry storm", False, False), ("Retry storm", True, True),
])
def test_correction_comparison(trial, monkeypatch, baseline, cite, mismatch):
    from app.services.groq_diagnosis import GroqDiagnosisService, MODEL
    from app.contracts import DiagnosisResult

    seen = []

    def simulate(self, incident, mode):
        seen.append(incident.model_dump_json())
        facts = self.memory.recall(incident)
        ids = ["INC-103"] if facts else []
        return DiagnosisResult(
            output=dict(summary="Check telemetry", confidence="low", hypotheses=[
                dict(cause="Lock contention" if facts else baseline,
                     supporting_incident_ids=ids if cite else [])]),
            memory_evidence=facts, source_incident_ids=ids,
            recalled_fact_ids=[f.fact_id for f in facts], mode=mode, model_id=MODEL,
            validation_status="valid", latency_ms=1,
        )

    monkeypatch.setattr(GroqDiagnosisService, "diagnose", simulate)
    execute, calls, banks, events = trial
    if mismatch:
        with pytest.raises(run.VerificationError, match="provenance"):
            execute(correction=True, mismatch=True)
    else:
        execute(correction=True)
        result, = [e for e in events() if e["event"] == "comparison"]
        assert result["improved"] == (cite and baseline == "Retry storm")
    assert len(seen) == 2 and seen[0] == seen[1] and "lock" not in seen[0].lower()
    assert calls == ["GET", "PUT", "recall", "retain", "list", "recall", "DELETE", "GET"]
    assert not banks
