from __future__ import annotations

from collections.abc import Iterable
from typing import Any
import re

from app.contracts import CitationValidationFailed, DiagnosisOutput


def validate_citations(output: DiagnosisOutput, allowed_incident_ids: set[str],
                       *, current_id: str | None = None) -> None:
    cited: set[str] = set()
    for hypothesis in output.hypotheses:
        cited.update(hypothesis.supporting_incident_ids)
    # The current incident can appear in prose but cannot support itself.
    unknown = cited - (allowed_incident_ids - {current_id})
    prose = re.sub(r"[\u2010-\u2015\u2212]", "-", output.model_dump_json())
    references = re.findall(r"\bINC-\d+\b", prose, re.IGNORECASE)
    unknown.update(ref for ref in references if ref.upper() not in allowed_incident_ids)
    if unknown:
        raise CitationValidationFailed(f"unknown incident citations: {sorted(unknown)}")


def confidence_signals(output: DiagnosisOutput, current: dict[str, Any], historical: Iterable[dict[str, Any]]) -> dict[str, Any]:
    supporting = {item for hypothesis in output.hypotheses for item in hypothesis.supporting_incident_ids}
    supporting.discard(current.get("incident_id"))
    contradictions = sum(len(hypothesis.contradicting_evidence) for hypothesis in output.hypotheses)
    completeness = sum(bool(current.get(key)) for key in ("symptoms", "metrics", "diagnostic_evidence", "deployment"))
    return {"independent_supporting_incidents": len(supporting), "contradicting_evidence": contradictions, "current_evidence_completeness": completeness, "historical_items": len(list(historical))}


def cap_confidence(output: DiagnosisOutput, signals: dict[str, Any]) -> DiagnosisOutput:
    thin = signals["independent_supporting_incidents"] < 1 or signals["current_evidence_completeness"] < 2
    if thin and output.confidence != "low":
        return output.model_copy(update={"confidence": "low"})
    if signals["contradicting_evidence"] and output.confidence == "high":
        return output.model_copy(update={"confidence": "medium"})
    return output
