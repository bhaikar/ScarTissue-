import json

import pytest
from app.contracts import Incident, MemoryMode
from app.history import FIXTURES, HISTORY_IDS, historical, seed_documents
from app.services.diagnosis_service import DiagnosisService
from app.services.fakes import FakeMemoryService
from scripts import live_gate, seed


def test_only_reviewed_history_enters_both_seeds_and_full_context():
    rows = json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"]
    docs = seed.documents()
    assert len(docs) == len(HISTORY_IDS) == 9
    assert [x["metadata"]["incident_id"] for x in docs] == [
        x["incident_id"] for x in live_gate.historical()
    ]
    assert "RB-RESOURCE" in next(d["content"] for d in docs if "INC-034" in d["document_id"])
    for row in rows:
        current = Incident.model_validate(row)
        prompt, evidence, allowed = DiagnosisService(FakeMemoryService()).assemble(
            current, MemoryMode.full_context
        )
        history = prompt.split('<DATA name="HISTORY_full_context">')[1].split("</DATA>")[0]
        assert not evidence
        assert allowed == HISTORY_IDS | {current.incident_id}
        assert {h["incident_id"] for h in json.loads(history)} == HISTORY_IDS - {current.incident_id}
        assert all(d["content"] in [h["text"] for h in json.loads(history)]
                   for d in docs if d["metadata"]["incident_id"] != current.incident_id)
        assert "INC-10" not in history


def test_unreviewed_ids_and_duplicates_do_not_silently_enter_history(tmp_path):
    row = json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"][0]
    path = tmp_path / "incidents.json"
    path.write_text(json.dumps({"incidents": [dict(row, incident_id="INC-105")]}))
    assert seed_documents(path) == []
    path.write_text(json.dumps({"incidents": [row, row]}))
    with pytest.raises(ValueError, match="Duplicate"):
        historical(path)
