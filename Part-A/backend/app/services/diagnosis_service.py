"""Assemble evidence and validate every diagnosis against its own sources."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Protocol

from app.contracts import CitationValidationFailed, DiagnosisResult, Incident, MemoryEvidence, MemoryMode, MemoryService, MemoryUnavailable
from app.history import HISTORY_IDS, seed_documents
from app.evidence import current_evidence
from app.prompts.diagnosis import build_diagnosis_prompt
from app.services.diagnosis_logic import cap_confidence, confidence_signals, validate_citations


# Keep the ranked fact text comparable in size to the nine fixture summaries.
# Retain lineage in the result without sending provider metadata to the model.
HISTORY_CHAR_BUDGET = 4200


def ranked_history(facts: list[MemoryEvidence], current_id: str):
    evidence, history = [], []
    remaining = HISTORY_CHAR_BUDGET - 2
    for fact in facts:
        source = fact.incident_id
        if not source or not fact.document_id or source == current_id:
            continue
        if fact.document_id.startswith("seed:") and source not in HISTORY_IDS:
            continue
        row = {"incident_id": source, "text": fact.text}
        value = json.dumps(row, ensure_ascii=False)
        size = len(value) + 5 * (value.count("<") + value.count(">")) + 2
        if size <= remaining:
            evidence.append(fact)
            history.append(row)
            remaining -= size
    if facts and not evidence:
        raise MemoryUnavailable("Recall returned no usable source-linked facts")
    return evidence, history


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
            evidence, history = ranked_history(self.memory.recall(observed), incident.incident_id)
        else:
            history = self._history(mode, incident)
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
            validate_citations(output, allowed, current_id=incident.incident_id)
        except CitationValidationFailed:
            status = "validation_failed"
            output = output.model_copy(update={"confidence": "low"})
        signals = confidence_signals(output, current_evidence(incident), [item.model_dump(mode="json") for item in evidence])
        output = cap_confidence(output, signals)
        return DiagnosisResult(output=output, memory_evidence=evidence, recalled_fact_ids=[item.fact_id for item in evidence], source_incident_ids=sorted(allowed - {incident.incident_id}), mode=mode, model_id=response.model_id, validation_status=status, latency_ms=round((time.perf_counter() - started) * 1000))
