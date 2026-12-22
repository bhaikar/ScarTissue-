"""Offline fakes for Part B integration (contracts remain proposed)."""
from __future__ import annotations

from time import perf_counter

from app.contracts import (
    AvoidedApproach,
    DiagnosisOutput,
    DiagnosisResult,
    DiagnosisService,
    Incident,
    MemoryEvidence,
    MemoryMode,
    MemoryService,
    MemoryDocument,
    Hypothesis,
    RecommendedAction,
)


class FakeMemoryService:
    def __init__(self, evidence: list[MemoryEvidence] | None = None) -> None:
        self._evidence = evidence or [
            MemoryEvidence(fact_id="fake:fact:017", document_id="seed:INC-017:postmortem", incident_id="INC-017", text="Increasing the DB pool FAILED and worsened saturation.", type="experience"),
            MemoryEvidence(fact_id="fake:fact:024", document_id="seed:INC-024:postmortem", incident_id="INC-024", text="Retry amplification matched a second incident; disabling retries SUCCEEDED.", type="experience"),
        ]
        self.retained: dict[str, MemoryDocument] = {}
        self.reset_count = 0

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        return list(self._evidence)

    def retain(self, doc: MemoryDocument) -> str:
        self.retained[doc.document_id] = doc
        return doc.document_id

    def list_memories(self, incident_id: str | None) -> list[MemoryEvidence]:
        if incident_id is None:
            return list(self._evidence)
        return [item for item in self._evidence if item.incident_id == incident_id]

    def reset(self) -> None:
        self.retained.clear()
        self.reset_count += 1


class FakeDiagnosisService:
    def __init__(self, memory: MemoryService | None = None) -> None:
        self.memory = memory or FakeMemoryService()

    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult:
        started = perf_counter()
        evidence = [] if mode is MemoryMode.off else self.memory.recall(incident)
        output = DiagnosisOutput(
            summary="Retry amplification is the leading hypothesis.",
            confidence="high" if evidence else "low",
            hypotheses=[Hypothesis(
                cause="retry amplification",
                current_evidence=list(incident.symptoms),
                supporting_incident_ids=["INC-017", "INC-024"] if evidence else [],
                contradicting_evidence=[],
            )],
            recommended_actions=[RecommendedAction(
                action="Disable batch retries and roll back",
                reason="This succeeded in the supporting incidents.",
            )],
            approaches_to_avoid=[AvoidedApproach(
                approach="Increase DB pool",
                reason="It FAILED and worsened saturation in INC-017.",
            )],
            missing_evidence=[] if evidence else ["retry and lock-wait metrics"],
        )
        return DiagnosisResult(
            output=output,
            memory_evidence=evidence,
            recalled_fact_ids=[item.fact_id for item in evidence],
            source_incident_ids=[item.incident_id for item in evidence if item.incident_id],
            mode=mode,
            model_id="fake/inc-101",
            validation_status="valid",
            latency_ms=round((perf_counter() - started) * 1000),
        )
