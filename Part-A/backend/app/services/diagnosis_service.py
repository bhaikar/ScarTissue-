"""Diagnosis orchestration; live Hindsight/Groq behavior remains unverified."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Protocol

from app.contracts import DiagnosisResult, DiagnosisOutput, Incident, MemoryEvidence, MemoryMode, MemoryService, MemoryUnavailable
from app.history import HISTORY_IDS, seed_documents
from app.evidence import current_evidence
from app.prompts.diagnosis import build_diagnosis_prompt
from app.services.diagnosis_logic import cap_confidence, confidence_signals, validate_citations


class DiagnosisClient(Protocol):
    def diagnose(self, prompt: str) -> Any: ...


class DiagnosisService:
    def __init__(self, memory: MemoryService, llm: DiagnosisClient | None = None, fixtures_path: Path | None = None) -> None:
        self.memory = memory
        self.llm = llm
        self.fixtures_path = fixtures_path or Path(__file__).resolve().parents[2] / "fixtures" / "incidents.json"

    def _history(self, mode: MemoryMode, incident: Incident) -> list[dict[str, Any]]:
        if mode != MemoryMode.full_context:
            return []
        return [
            {"incident_id": doc.metadata["incident_id"], "text": doc.content}
            for doc in seed_documents(self.fixtures_path)
            if doc.metadata["incident_id"] != incident.incident_id
        ]

    def assemble(self, incident: Incident, mode: MemoryMode) -> tuple[str, list[MemoryEvidence], set[str]]:
        evidence: list[MemoryEvidence] = []
        if mode is MemoryMode.on:
            observed = Incident.model_validate(current_evidence(incident))
            evidence = [
                fact for fact in self.memory.recall(observed)
                if fact.incident_id != incident.incident_id
                and (not (fact.document_id or "").startswith("seed:")
                     or fact.incident_id in HISTORY_IDS)
            ]
        history = [item.model_dump(mode="json") for item in evidence] if mode is MemoryMode.on else self._history(mode, incident)
        allowed = {incident.incident_id}
        allowed.update(item.incident_id for item in evidence if item.incident_id)
        allowed.update(item.get("incident_id") for item in history if isinstance(item, dict) and item.get("incident_id"))
        return build_diagnosis_prompt(incident, mode, history), evidence, {item for item in allowed if item}

    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult:
        started = time.perf_counter()
        prompt, evidence, allowed = self.assemble(incident, mode)
        if self.llm is None:
            raise RuntimeError("DiagnosisClient is required for diagnosis")
        response = self.llm.diagnose(prompt)
        output = response.output
        status = "valid"
        try:
            validate_citations(output, allowed)
        except Exception:
            status = "validation_failed"
        signals = confidence_signals(output, current_evidence(incident), [item.model_dump(mode="json") for item in evidence])
        output = cap_confidence(output, signals)
        return DiagnosisResult(output=output, memory_evidence=evidence, recalled_fact_ids=[item.fact_id for item in evidence], source_incident_ids=sorted({item.incident_id for item in evidence if item.incident_id}), mode=mode, model_id=response.model_id, validation_status=status, latency_ms=round((time.perf_counter() - started) * 1000))
