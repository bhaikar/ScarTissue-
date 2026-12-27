from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from sqlmodel import Session, select

from app.config import settings
from app.database import engine
from app.models.database import LearningRecord
from app.services.learning_service import document_for, scope_filter
from app.services.hindsight_evidence import linked_facts
from app.services.live_hindsight import LiveHindsightMemory
from app.services.offline_hindsight import OfflineHindsightMemory
from app.contracts import (
    AvoidedApproach,
    Confidence,
    DiagnosisOutput,
    DiagnosisResult,
    DiagnosisService,
    Hypothesis,
    Incident,
    MemoryDocument,
    MemoryEvidence,
    MemoryMode,
    MemoryService,
    RecommendedAction,
    CitationValidationFailed,
)


class FakeMemoryService:
    def __init__(self, *, persisted=False, scope=("fake", None)) -> None:
        self.scope = scope
        self.persisted = persisted
        self._evidence: list[MemoryEvidence] = [
            MemoryEvidence(
                fact_id="fact-inc-017-root",
                document_id="seed:INC-017:postmortem",
                incident_id="INC-017",
                text="Retry amplification saturated checkout database. Increasing the connection pool failed; disabling batch retries resolved the incident.",
                type="experience",
            ),
            MemoryEvidence(
                fact_id="fact-inc-024-retry",
                document_id="seed:INC-024:postmortem",
                incident_id="INC-024",
                text="Unbounded retries saturated payment workers. A retry budget and disabling batch retries restored service.",
                type="experience",
            ),
            MemoryEvidence(
                fact_id="fact-inc-023-lock",
                document_id="seed:INC-023:postmortem",
                incident_id="INC-023",
                text="Lock waits after a schema migration caused saturation. Retry changes were not the cause.",
                type="experience",
            ),
            MemoryEvidence(
                fact_id="fact-inc-029-cert",
                document_id="seed:INC-029:postmortem",
                incident_id="INC-029",
                text="TLS certificate validation failures caused checkout timeouts while database metrics stayed normal.",
                type="experience",
            ),
        ]

    @staticmethod
    def matching_seeds(incident: Incident) -> set[str]:
        current = " ".join(incident.symptoms).lower()
        if "certificate" in current or "tls" in current:
            seed_ids = {"INC-029"}
        elif "lock" in current or "migration" in current:
            seed_ids = {"INC-023"}
        elif incident.deployment and (incident.deployment.retry_attempts or 0) > 5:
            seed_ids = {"INC-017", "INC-024"}
        else:
            return set()
        return seed_ids

    def seed_history(self, incident: Incident) -> list[MemoryEvidence]:
        return [fact for fact in self._evidence
                if fact.document_id.startswith("seed:") and fact.incident_id != incident.incident_id]

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        seed_ids = self.matching_seeds(incident)
        if not seed_ids:
            return []
        # Only transfer lessons between different incidents sharing the same change.
        sources = {row.incident_id for row in load_incidents()
                   if row.deployment and incident.deployment and row.deployment.change_summary
                   and row.deployment.change_summary == incident.deployment.change_summary
                   and row.service == incident.service and row.environment == incident.environment}
        return [fact for fact in self.list_memories()
                if fact.incident_id != incident.incident_id and
                (fact.incident_id in seed_ids if fact.document_id.startswith("seed:")
                 else fact.incident_id in sources)]

    @staticmethod
    def evidence(doc):
        return MemoryEvidence(
            fact_id=f"fact-{doc.document_id}", document_id=doc.document_id,
            incident_id=doc.metadata["incident_id"], text=doc.content,
            type="experience", occurred_start=doc.timestamp,
        )

    def retain(self, doc):
        evidence = self.evidence(doc)
        if not self.persisted:
            self._evidence = [e for e in self._evidence if e.document_id != doc.document_id]
            self._evidence.append(evidence)
        return evidence.document_id

    def list_memories(self, incident_id: str | None = None):
        facts = list(self._evidence)
        if self.persisted:
            # The demo projects confirmed SQLite rows, including after a restart.
            sources = {i.incident_id: i for i in load_incidents()}
            with Session(engine) as session:
                rows = session.exec(select(LearningRecord).where(
                    LearningRecord.memory_status == "retained", scope_filter(self.scope)
                ).order_by(LearningRecord.created_at)).all()
                for record in rows:
                    if record.incident_id in sources:
                        doc = (MemoryDocument.model_validate_json(record.memory_document_json)
                               if record.memory_document_json else document_for(record, sources[record.incident_id]))
                        if record.hindsight_document_id == doc.document_id:
                            facts.append(self.evidence(doc))
        return [e for e in facts if incident_id is None or e.incident_id == incident_id]

    def reset(self) -> None:
        self.__init__(persisted=self.persisted, scope=self.scope)


class FakeDiagnosisService:
    def __init__(self, memory: MemoryService | None = None) -> None:
        self.memory = memory or FakeMemoryService()
        # Full context uses fixed local seeds and never invokes a provider.
        self.history = FakeMemoryService()

    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult:
        started = time.perf_counter()
        recalled = []
        if mode == MemoryMode.on:
            recalled = linked_facts(self.memory.recall(incident), exclude_incident=incident.incident_id)
        # Only local services supply complete renderer-owned records. Extracted
        # facts remain visible, but cannot synthesize instructions or citations.
        evidence = recalled if isinstance(self.memory, (FakeMemoryService, OfflineHindsightMemory)) else []
        history = recalled
        if mode == MemoryMode.full_context:
            history = self.history.seed_history(incident)
            relevant = self.history.matching_seeds(incident)
            evidence = [fact for fact in history if fact.incident_id in relevant]
        current = " ".join(incident.symptoms).lower()
        deployment = incident.deployment
        retry_signal = bool(deployment and deployment.retry_attempts and deployment.retry_attempts > 5)
        lock_signal = "lock" in current or "migration" in current
        cert_signal = "certificate" in current or "tls" in current

        if cert_signal:
            summary = "Certificate expiry is the leading hypothesis."
            confidence = Confidence.high
            cause = "Certificate validation failure"
            actions = [RecommendedAction(action="Verify certificate expiry and rotate the certificate", reason="TLS errors are direct current evidence.")]
        elif lock_signal:
            summary = "Lock contention is more likely than retry amplification."
            confidence = Confidence.high
            cause = "Database lock contention after migration"
            actions = [RecommendedAction(action="Inspect lock waits and migration state", reason="Lock evidence contradicts retry-based diagnosis.")]
        elif retry_signal:
            summary = "Retry amplification is the leading hypothesis."
            confidence = Confidence.high if evidence else Confidence.medium
            cause = "Retry amplification after recent deployment"
            actions = [RecommendedAction(action="Inspect retry-driven request amplification", reason="Retry attempts increased before connection saturation.")]
        else:
            summary = "Evidence is insufficient to identify a reliable root cause."
            confidence = Confidence.low
            cause = "Undetermined"
            actions = [RecommendedAction(action="Collect deployment, dependency-volume, lock-wait, and certificate evidence", reason="Current signals do not distinguish likely causes.")]

        supporting = list(dict.fromkeys(e.incident_id for e in evidence if e.incident_id))
        avoided = []
        if retry_signal and any(e.document_id == "seed:INC-017:postmortem" for e in evidence):
            avoided.append(AvoidedApproach(approach="Increase the database connection pool immediately",
                                           reason="This worsened saturation in INC-017."))
        contradicting = []
        for fact in evidence:
            if not fact.document_id.startswith("incident:"):
                continue
            # Only renderer-owned labels determine how a lesson is displayed.
            fields = dict(line.split(": ", 1) for line in fact.text.splitlines() if ": " in line)
            if "Corrected fact" in fields:
                if not {"Wrong hypothesis", "Supporting evidence"} <= fields.keys():
                    continue
                cause = fields["Corrected fact"]
                summary = f"Check the engineer correction from {fact.incident_id}: {cause}"
                confidence = Confidence.low
                actions = [RecommendedAction(action="Verify the corrected explanation against current evidence",
                                             reason=fields["Supporting evidence"])]
                contradicting = [f"Earlier hypothesis challenged: {fields['Wrong hypothesis']}"]
            elif "SUCCEEDED" in fields:
                if not {"Verification", "Applicability conditions", "Contradiction conditions"} <= fields.keys():
                    continue
                actions.insert(0, RecommendedAction(
                    action=f"Review the prior fix: {fields['SUCCEEDED']}",
                    reason=f"{fact.incident_id}: {fields['Verification']}. Check applicability: "
                           f"{fields['Applicability conditions']}. Exclude: {fields['Contradiction conditions']}",
                ))
            else:
                outcome = "FAILED" if "FAILED" in fields else "PARTIAL"
                if outcome not in fields or "Verification" not in fields:
                    continue
                avoided.append(AvoidedApproach(approach=fields[outcome],
                    reason=f"{outcome} in {fact.incident_id}: {fields['Verification']}"))

        output = DiagnosisOutput(
            summary=summary,
            confidence=confidence,
            hypotheses=[Hypothesis(cause=cause, current_evidence=incident.symptoms[:4], supporting_incident_ids=supporting, contradicting_evidence=contradicting)],
            recommended_actions=actions,
            approaches_to_avoid=avoided,
            missing_evidence=[] if confidence == Confidence.high else ["Database lock-wait metrics", "Dependency request volume before and after deployment"],
        )
        allowed_incidents = {incident.incident_id, *(e.incident_id for e in evidence if e.incident_id)}
        cited_incidents = {item for hypothesis in output.hypotheses for item in hypothesis.supporting_incident_ids}
        if not cited_incidents.issubset(allowed_incidents):
            raise CitationValidationFailed("Diagnosis cited an incident absent from current or recalled evidence")
        return DiagnosisResult(
            output=output,
            memory_evidence=recalled,
            recalled_fact_ids=[e.fact_id for e in recalled],
            source_incident_ids=list(dict.fromkeys(e.incident_id for e in history if e.incident_id)),
            mode=mode,
            model_id=settings.llm_model,
            validation_status="valid",
            latency_ms=max(1, int((time.perf_counter() - started) * 1000)),
        )


def build_memory(mode: str, *, approved_bank: str | None = None) -> MemoryService:
    # Only the verification caller may supply a bank. App startup never does.
    if mode == "hindsight_live" and approved_bank:
        return LiveHindsightMemory(approved_bank=approved_bank)
    if mode == "fake":
        return FakeMemoryService(persisted=True)
    if mode == "hindsight_offline":
        return OfflineHindsightMemory(FakeMemoryService(persisted=True, scope=OfflineHindsightMemory.scope))
    raise ValueError("Part B supports only DEMO_MODE=fake or hindsight_offline")


memory_service = build_memory(settings.demo_mode)
diagnosis_service: DiagnosisService = FakeDiagnosisService(memory_service)


def load_incidents() -> list[Incident]:
    path = Path(__file__).parents[2] / "fixtures" / "incidents.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Incident.model_validate(item) for item in data]
