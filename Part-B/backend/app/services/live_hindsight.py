"""Opt-in memory service for a separately approved, disposable verification run."""
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from app.contracts import Incident, MemoryDocument, MemoryEvidence, MemoryUnavailable
from app.services.hindsight_evidence import linked_facts
from app.services.offline_hindsight import PART_A, PYTHON, recall_input

WORKER = Path(__file__).with_name("hindsight_live_worker.py")


class LiveHindsightMemory:
    """No demo reset, bank management, automatic fallback or implicit credentials."""

    def __init__(self, *, approved_bank: str):
        if not re.fullmatch(r"scartissue-verify-[a-f0-9]{32}", approved_bank):
            raise ValueError("Expected a dedicated temporary verification bank")
        self.bank_id = approved_bank

    @property
    def scope(self) -> tuple[str, str]:
        return ("hindsight_live", self.bank_id)

    def _request(self, operation: str, **payload):
        # Both an explicit caller and an operator-selected bank are necessary.
        if os.environ.get("SCARTISSUE_APPROVED_BANK") != self.bank_id:
            raise MemoryUnavailable("Hindsight verification is disabled")
        url = os.environ.get("HINDSIGHT_API_URL", "")
        key = os.environ.get("HINDSIGHT_API_KEY", "")
        try:
            target = urlsplit(url)
        except ValueError:
            raise MemoryUnavailable("Invalid Hindsight endpoint") from None
        if (target.scheme != "https" or not target.hostname or target.username is not None
                or target.query or target.fragment or not key.strip()):
            raise MemoryUnavailable("Missing or invalid Hindsight configuration")
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
        env.update(HINDSIGHT_API_URL=url, HINDSIGHT_API_KEY=key, SCARTISSUE_APPROVED_BANK=self.bank_id)
        try:
            proc = subprocess.run(
                [str(PYTHON), "-I", "-B", str(WORKER)], cwd=PART_A, env=env,
                input=json.dumps(dict(operation=operation, bank=self.bank_id, **payload)),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
                timeout=25, encoding="utf-8",
            )
            return json.loads(proc.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise MemoryUnavailable("Hindsight operation failed") from None

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        response = self._request("recall", incident=recall_input(incident))
        return linked_facts(response, exclude_incident=incident.incident_id)

    def list_memories(self, incident_id: str | None = None) -> list[MemoryEvidence]:
        facts = linked_facts(self._request("list", incident_id=incident_id))
        if incident_id is not None and any(f.incident_id != incident_id for f in facts):
            raise MemoryUnavailable("Unexpected incident in Hindsight results")
        return facts

    def retain(self, doc: MemoryDocument) -> str:
        match = re.fullmatch(r"incident:(INC-[0-9]+):(correction|resolution):[A-Za-z0-9_-]+", doc.document_id)
        if (not match or "org:demo" not in doc.tags or doc.metadata.get("incident_id") != match[1]
                or doc.metadata.get("record_kind") != match[2]):
            raise MemoryUnavailable("Invalid learning document")
        ack = self._request("retain", document=doc.model_dump(mode="json"))
        if ack != doc.document_id:
            raise MemoryUnavailable("Hindsight document identity was not confirmed")
        return ack

    def reset(self) -> None:
        raise MemoryUnavailable("Remote reset is disabled")
