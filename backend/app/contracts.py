"""Shared Part A/Part B contracts (PROPOSED, pending joint review)."""
from __future__ import annotations

from enum import Enum
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemoryMode(str, Enum):
    off = "off"
    on = "on"
    full_context = "full_context"


class Incident(BaseModel):
    model_config = ConfigDict(extra="allow")
    incident_id: str
    service: str
    environment: str
    severity: str
    started_at: str
    resolved_at: str | None = None
    symptoms: list[str] = Field(default_factory=list)
    metrics: dict[str, str | int | float | bool] = Field(default_factory=dict)
    deployment: dict[str, object] = Field(default_factory=dict)
    logs: str = ""
    diagnostic_evidence: list[str] = Field(default_factory=list)
    attempts: list[dict[str, object]] = Field(default_factory=list)
    confirmed_root_cause: str | None = None
    verified_resolution: str | None = None
    applicability_conditions: list[str] = Field(default_factory=list)
    contradiction_conditions: list[str] = Field(default_factory=list)
    preventive_action: str | None = None


class MemoryEvidence(BaseModel):
    fact_id: str
    document_id: str | None
    incident_id: str | None
    text: str
    type: str
    occurred_start: str | None = None
    occurred_end: str | None = None


class MemoryDocument(BaseModel):
    document_id: str
    content: str
    timestamp: str
    metadata: dict[str, str]
    tags: list[str]


class Hypothesis(BaseModel):
    cause: str
    current_evidence: list[str] = Field(default_factory=list)
    supporting_incident_ids: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)


class RecommendedAction(BaseModel):
    action: str
    reason: str
    requires_approval: Literal[True] = True


class AvoidedApproach(BaseModel):
    approach: str
    reason: str


class DiagnosisOutput(BaseModel):
    summary: str
    confidence: Literal["low", "medium", "high"]
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)
    approaches_to_avoid: list[AvoidedApproach] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)

    @field_validator("recommended_actions")
    @classmethod
    def all_actions_require_approval(cls, actions: list[RecommendedAction]) -> list[RecommendedAction]:
        if any(action.requires_approval is not True for action in actions):
            raise ValueError("every recommended action must require approval")
        return actions


class DiagnosisResult(BaseModel):
    output: DiagnosisOutput
    memory_evidence: list[MemoryEvidence]
    recalled_fact_ids: list[str]
    source_incident_ids: list[str]
    mode: MemoryMode
    model_id: str
    validation_status: Literal["valid", "validation_failed"]
    latency_ms: int = Field(ge=0)


class MemoryService(Protocol):
    def recall(self, incident: Incident) -> list[MemoryEvidence]: ...
    def retain(self, doc: MemoryDocument) -> str: ...
    def list_memories(self, incident_id: str | None) -> list[MemoryEvidence]: ...
    def reset(self) -> None: ...


class DiagnosisService(Protocol):
    def diagnose(self, incident: Incident, mode: MemoryMode) -> DiagnosisResult: ...


class MemoryUnavailable(Exception):
    pass


class ModelUnavailable(Exception):
    pass


class ModelOutputInvalid(Exception):
    pass


class CitationValidationFailed(Exception):
    pass
