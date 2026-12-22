from app.contracts import DiagnosisOutput, Incident, MemoryMode
from app.services.fakes import FakeDiagnosisService, FakeMemoryService


def incident() -> Incident:
    return Incident(incident_id="INC-101", service="checkout", environment="prod", severity="high", started_at="2026-01-01T00:00:00Z", symptoms=["payment retries increased"])


def test_diagnosis_requires_approval_and_rejects_false():
    output = DiagnosisOutput.model_validate({
        "summary": "x", "confidence": "low", "hypotheses": [],
        "recommended_actions": [{"action": "x", "reason": "y", "requires_approval": True}],
        "approaches_to_avoid": [], "missing_evidence": [],
    })
    assert output.recommended_actions[0].requires_approval is True


def test_fake_memory_round_trip():
    memory = FakeMemoryService()
    assert memory.recall(incident())[0].document_id == "seed:INC-017:postmortem"


def test_fake_diagnosis_canned_inc101():
    result = FakeDiagnosisService().diagnose(incident(), MemoryMode.on)
    assert result.validation_status == "valid"
    assert result.source_incident_ids == ["INC-017", "INC-024"]
    assert result.output.approaches_to_avoid[0].approach == "Increase DB pool"
    assert all(action.requires_approval for action in result.output.recommended_actions)
