import json
from pathlib import Path
import pytest
from app.contracts import Incident, MemoryEvidence, MemoryMode, MemoryUnavailable
from app.services.diagnosis_service import DiagnosisService

ROOT = Path(__file__).resolve().parents[1]

def incident(id="INC-101"):
    data=json.loads((ROOT/"fixtures/incidents.json").read_text())
    return Incident.model_validate(next(x for x in data["incidents"] if x["incident_id"]==id))

class MemoryUnavailableStub:
    def recall(self, incident): raise MemoryUnavailable("offline")

class LLMStub:
    def diagnose(self, prompt):
        from app.contracts import DiagnosisOutput
        return type("Response", (), {"output": DiagnosisOutput(summary="x", confidence="low", hypotheses=[], recommended_actions=[], approaches_to_avoid=[], missing_evidence=[]), "model_id":"offline"})()

def test_modes_assemble_history():
    service=DiagnosisService(MemoryUnavailableStub(), LLMStub())
    assert '<DATA name="HISTORY_off">' in service.assemble(incident(), MemoryMode.off)[0]
    assert len(service.assemble(incident(), MemoryMode.full_context)[1]) == 0

def test_on_propagates_memory_failure():
    with pytest.raises(MemoryUnavailable): DiagnosisService(MemoryUnavailableStub(), LLMStub()).assemble(incident(), MemoryMode.on)


@pytest.mark.parametrize("mode,support,summary,status", [
    (MemoryMode.off, [], "Current INC-101", "valid"),
    (MemoryMode.off, ["INC-101"], "Self support", "validation_failed"),
    (MemoryMode.off, ["INC-017"], "No history", "validation_failed"),
    (MemoryMode.on, ["INC-017"], "Prior INC-999", "validation_failed"),
    (MemoryMode.on, ["INC-017"], "Prior INC\u2011999", "validation_failed"),
    (MemoryMode.on, ["INC-017"], "Prior INC-017", "valid"),
    (MemoryMode.full_context, ["INC-023"], "Prior INC-023", "valid"),
])
def test_citations_are_scoped_to_the_actual_mode(mode, support, summary, status):
    from unittest.mock import Mock
    from app.contracts import DiagnosisOutput
    from app.services.fakes import FakeMemoryService
    llm = Mock()
    llm.diagnose.return_value.model_id = "offline"
    llm.diagnose.return_value.output = DiagnosisOutput(
        summary=summary, confidence="high",
        hypotheses=[dict(cause="retry", supporting_incident_ids=support)],
    )
    result = DiagnosisService(FakeMemoryService(), llm).diagnose(incident(), mode)
    assert result.validation_status == status
    assert result.output.hypotheses[0].supporting_incident_ids == support
    if status != "valid" or not support:
        assert result.output.confidence == "low"
    if mode is MemoryMode.full_context:
        assert len(result.source_incident_ids) == 9
        assert not result.recalled_fact_ids


def test_budget_counts_only_source_linked_facts_shown_to_the_model():
    from app.services.diagnosis_service import HISTORY_CHAR_BUDGET
    from app.services.fakes import FakeMemoryService
    facts = FakeMemoryService().recall(incident())
    facts[0].text = ">" * HISTORY_CHAR_BUDGET
    service = DiagnosisService(FakeMemoryService(facts))
    prompt, evidence, allowed = service.assemble(incident(), MemoryMode.on)
    assert evidence == facts[1:] and allowed == {"INC-101", "INC-024"}
    assert "INC-017" not in prompt
    assert facts[1].text in prompt and facts[1].fact_id not in prompt
    facts[1].document_id = None
    with pytest.raises(MemoryUnavailable):
        service.assemble(incident(), MemoryMode.on)
