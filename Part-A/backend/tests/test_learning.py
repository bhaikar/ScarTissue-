import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.contracts import DiagnosisOutput, MemoryUnavailable
from app.rendering.learning import retain_lesson
from app.rendering import render_resolution
from scripts.learning_check import run, scenario


def test_lessons_are_distinct_stable_and_preserve_evidence():
    target, correction, resolution = scenario()
    assert scenario() == (target, correction, resolution)
    assert correction.document_id == "incident:INC-103:correction:001"
    assert resolution.document_id == "incident:INC-103:resolution:001"
    assert "supersedes" in correction.content and "Engineer confidence: high" in correction.content
    assert "SUCCEEDED" not in correction.content
    assert "SUCCEEDED: Fix lock index" in resolution.content
    assert "no lock waits" in resolution.content
    assert resolution.metadata["record_kind"] == "resolution"
    memory = Mock()
    memory.retain.return_value = "wrong"
    with pytest.raises(MemoryUnavailable):
        retain_lesson(memory, correction)


@pytest.mark.parametrize("outcome", ["failed", "partial", "succeeded"])
def test_resolution_validates_evidence_and_preserves_outcome(outcome):
    row = dict(resolution_id="001", incident_id="INC-103", confirmed_root_cause="locks",
               outcome=outcome, action="Retry", verification_evidence=["timeouts", "lock waits"])
    assert outcome.upper() + ": Retry" in render_resolution(row)
    for invalid in (dict(verification_evidence=[" "]), dict(outcome="unknown")):
        with pytest.raises(ValueError):
            render_resolution({**row, **invalid})


def test_three_stages_rely_on_actual_retained_content():
    client, model, docs, report = Mock(), Mock(), {}, {}
    client.retain.side_effect = lambda bank, **kw: (
        docs.update({kw["document_id"]: kw["content"]}) or {"success": True, "bank_id": bank})
    client.recall.side_effect = lambda *a, **kw: {"results": [
        {"id": key, "document_id": key, "text": text, "type": "experience"}
        for key, text in docs.items()
    ]}
    client.documents.list_documents = AsyncMock(side_effect=lambda *a, **kw: SimpleNamespace(
        total=len(docs), items=[SimpleNamespace(id=k) for k in docs]))
    client.delete_bank.return_value.success = True

    def answer(prompt):
        learned = "lock contention" in prompt
        output = DiagnosisOutput(summary="Check waits", confidence="low", hypotheses=[{
            "cause": "lock contention" if learned else "retries",
            "supporting_incident_ids": ["INC-103"] if learned else [],
        }])
        return SimpleNamespace(output=output, model_id="offline")

    model.diagnose.side_effect = answer
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        assert run(client, model, report, 0)
        assert len(report["operations"]) == 8
        assert len(docs) == 2
        client.delete_bank.assert_called_once_with(client.create_bank.call_args.args[0])
        assert client.recall.call_count == 3
        assert len({c.kwargs["query"] for c in client.recall.call_args_list}) == 1
    finally:
        loop.close()
        asyncio.set_event_loop(None)


def test_cleanup_on_failure_only_after_creation():
    client = Mock()
    client.create_bank.side_effect = RuntimeError()
    with pytest.raises(RuntimeError):
        run(client, Mock(), {}, 0)
    client.delete_bank.assert_not_called()
    client.create_bank.side_effect = None
    client.recall.side_effect = RuntimeError()
    with pytest.raises(MemoryUnavailable):
        run(client, Mock(), {}, 0)
    client.delete_bank.assert_called_once_with(client.create_bank.call_args.args[0])
