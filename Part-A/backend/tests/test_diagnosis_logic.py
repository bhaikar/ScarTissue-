import pytest
from app.contracts import DiagnosisOutput, CitationValidationFailed
from app.services.diagnosis_logic import cap_confidence, confidence_signals, validate_citations

def output(ids=None, confidence="high"):
    return DiagnosisOutput(summary="x", confidence=confidence, hypotheses=[{"cause":"x", "supporting_incident_ids": ids or [], "current_evidence": [], "contradicting_evidence": []}], recommended_actions=[], approaches_to_avoid=[], missing_evidence=[])

def test_unknown_citation_rejected():
    with pytest.raises(CitationValidationFailed):
        validate_citations(output(["INC-999"]), {"INC-101", "INC-017"})

def test_valid_citation_accepted():
    validate_citations(output(["INC-017"]), {"INC-017"})

def test_thin_signals_cap_confidence():
    result = cap_confidence(output(["INC-017"], "high"), confidence_signals(output(["INC-017"], "high"), {"symptoms": []}, []))
    assert result.confidence == "low"


def test_contradictory_evidence_limits_high_confidence():
    answer = output(["INC-017"])
    answer.hypotheses[0].contradicting_evidence.append("Lock waits spiked")
    signals = confidence_signals(answer, {"symptoms": ["timeouts"], "metrics": {"cpu": 90}}, [])
    assert cap_confidence(answer, signals).confidence == "medium"
