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
