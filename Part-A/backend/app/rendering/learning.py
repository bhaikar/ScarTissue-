"""Build immutable learning documents from an existing local record."""
from __future__ import annotations

import re
from datetime import datetime

from app.contracts import Incident, MemoryDocument, MemoryService, MemoryUnavailable
from app.rendering.renderers import render_correction, render_resolution


def learning_document(incident: Incident, kind: str, record_id: str, payload: dict,
                      *, recorded_at: str) -> MemoryDocument:
    """The caller must persist the record ID and event time before attempting retention."""
    if kind not in {"correction", "resolution"}:
        raise ValueError("Unknown learning kind")
    if not re.fullmatch(r"INC-\d+", incident.incident_id) or not re.fullmatch(r"[\w-]+", record_id):
        raise ValueError("Invalid learning identity")
    timestamp = (incident.resolved_at if kind == "resolution" else None) or recorded_at
    if datetime.fromisoformat(timestamp).tzinfo is None:
        raise ValueError("Learning timestamp must include a timezone")
    fields = {**payload, "incident_id": incident.incident_id, f"{kind}_id": record_id}
    if kind == "correction":
        text = render_correction(fields)
    else:
        text = render_resolution({**fields, "action": payload["action_taken"],
                                  "confirmed_root_cause": payload["root_cause"]})
    return MemoryDocument(
        document_id=f"incident:{incident.incident_id}:{kind}:{record_id}",
        content=f"Service: {incident.service}\n{text}",
        timestamp=timestamp,
        metadata={"incident_id": incident.incident_id, "record_kind": kind,
                  "service": incident.service, "environment": incident.environment,
                  "severity": incident.severity},
        tags=["org:demo", f"service:{incident.service}", f"env:{incident.environment}"],
    )


def retain_lesson(memory: MemoryService, document: MemoryDocument) -> str:
    if memory.retain(document) != document.document_id:
        raise MemoryUnavailable("Learning document ID was not confirmed")
    return document.document_id
