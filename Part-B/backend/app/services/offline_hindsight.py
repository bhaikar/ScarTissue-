"""Part B bridge to Part A's Hindsight adapter, with a local-only transport."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from app.contracts import Incident, MemoryDocument, MemoryEvidence, MemoryUnavailable

if TYPE_CHECKING:
    from app.services.diagnosis_service import FakeMemoryService


PART_A = Path(__file__).resolve().parents[4] / "Part-A/backend"
PYTHON = PART_A / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WORKER = Path(__file__).with_name("hindsight_worker.py")
FACTS = TypeAdapter(list[MemoryEvidence])


def recall_input(incident: Incident) -> dict:
    """Project current observations only, using Part A's metric and deployment keys."""
    data = incident.model_dump(mode="json", include={
        "incident_id", "service", "environment", "severity", "started_at", "symptoms",
    })
    metrics = {m.name: m.during for m in incident.metrics if m.during is not None}
    deploy = incident.deployment
    if deploy:
        data["deployment"] = {"id": deploy.deployment_id, "change": deploy.change_summary}
        if deploy.previous_retry_attempts is not None:
            metrics["retry_attempts_before"] = deploy.previous_retry_attempts
        if deploy.retry_attempts is not None:
            metrics["retry_attempts_after"] = deploy.retry_attempts
    return {**data, "metrics": metrics}


def run_worker(operation: str, **payload):
    # Only OS necessities cross this boundary. Neither keys nor the database URL
    # belong in the child, its command line, or its error messages.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
    try:
        proc = subprocess.run(
            [str(PYTHON), "-I", "-B", str(WORKER)],
            cwd=PART_A, env=env, input=json.dumps({"operation": operation, **payload}),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
            timeout=15, encoding="utf-8",
        )
        return json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
        raise MemoryUnavailable("Offline Hindsight worker unavailable") from None


class OfflineHindsightMemory:
    """SQLite supplies simulated search results. The SDK never sees a live bank."""

    scope = ("hindsight_offline", "offline-demo")

    def __init__(self, local: FakeMemoryService):
        self.local = local

    @staticmethod
    def _facts(operation: str, rows: list[MemoryEvidence], **payload) -> list[MemoryEvidence]:
        try:
            response = run_worker(operation, facts=FACTS.dump_python(rows, mode="json"), **payload)
            facts = FACTS.validate_python(response)
        except ValidationError:
            raise MemoryUnavailable("Malformed Hindsight evidence") from None
        # The local diagnosis renderer assumes intact documents from our fixtures.
        # Reject unlinked, altered or unexpected facts before parsing any labels.
        expected = {row.fact_id: row for row in rows}
        if any(not f.document_id or not f.incident_id or expected.get(f.fact_id) != f for f in facts):
            raise MemoryUnavailable("Unverified Hindsight evidence")
        return facts

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        return self._facts("recall", self.local.recall(incident), incident=recall_input(incident))

    def list_memories(self, incident_id: str | None = None) -> list[MemoryEvidence]:
        return self._facts("list", self.local.list_memories(), incident_id=incident_id)

    def retain(self, doc: MemoryDocument) -> str:
        ack = run_worker("retain", document=doc.model_dump(mode="json"))
        if ack != doc.document_id:
            raise MemoryUnavailable("Missing retention acknowledgement")
        # submit_learning commits this ID only after a synchronous acknowledgement.
        return ack

    def reset(self) -> None:
        self.local.reset()
