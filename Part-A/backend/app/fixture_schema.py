from __future__ import annotations
from pydantic import BaseModel, Field, ConfigDict

class Attempt(BaseModel):
    action: str
    outcome: str
    verification: str

class IncidentFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    incident_id: str
    service: str
    environment: str
    severity: str
    started_at: str
    resolved_at: str
    symptoms: list[str] = Field(min_length=1)
    metrics: dict[str, str | int | float | bool]
    deployment: dict[str, str]
    logs: str
    diagnostic_evidence: list[str]
    attempts: list[Attempt] = Field(min_length=1)
    confirmed_root_cause: str | None
    verified_resolution: str
    applicability_conditions: list[str]
    contradiction_conditions: list[str]
    preventive_action: str

class Runbook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    runbook_id: str
    title: str
    steps: list[str] = Field(min_length=2)
    outcomes: dict[str, str]

class IncidentSet(BaseModel):
    incidents: list[IncidentFixture]

class RunbookSet(BaseModel):
    runbooks: list[Runbook]
