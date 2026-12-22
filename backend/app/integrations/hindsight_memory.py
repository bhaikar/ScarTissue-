"""Hindsight-backed MemoryService.

UNVERIFIED against live Hindsight Cloud.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from hindsight_client import Hindsight

from app.contracts import Incident, MemoryDocument, MemoryEvidence, MemoryUnavailable
from app.services.memory_service import build_recall_query


class HindsightMemoryService:
    """Adapter using signatures verified against hindsight-client 1.2.1."""

    def __init__(self, client: Hindsight, *, bank_id: str, golden_bank_id: str = "scar-tissue-golden", demo_bank_id: str = "scar-tissue-demo") -> None:
        self.client = client
        self.bank_id = bank_id
        self.golden_bank_id = golden_bank_id
        self.demo_bank_id = demo_bank_id

    @staticmethod
    def _incident_id(document_id: str | None, metadata: dict[str, Any]) -> str | None:
        if metadata.get("incident_id"):
            return str(metadata["incident_id"])
        match = re.search(r"(?:seed|incident):([^:]+)", document_id or "")
        return match.group(1) if match else None

    @classmethod
    def _map_fact(cls, fact: Any) -> MemoryEvidence:
        data = fact if isinstance(fact, dict) else fact.model_dump(mode="json")
        metadata = data.get("metadata") or {}
        document_id = data.get("document_id")
        return MemoryEvidence(
            fact_id=str(data.get("id") or data.get("fact_id")),
            document_id=document_id,
            incident_id=cls._incident_id(document_id, metadata),
            text=str(data.get("text") or ""),
            type=str(data.get("type") or "world"),
            occurred_start=data.get("occurred_start"),
            occurred_end=data.get("occurred_end"),
        )

    @staticmethod
    def _response_items(response: Any) -> list[Any]:
        """Return facts from a successful response; an empty list is a valid empty recall."""
        data = response if isinstance(response, dict) else response.model_dump(mode="json")
        for key in ("results", "facts", "memories"):
            if isinstance(data.get(key), list):
                return data[key]
        return []

    @classmethod
    def _map_recall_response(cls, response: Any) -> list[MemoryEvidence]:
        return [cls._map_fact(item) for item in cls._response_items(response)]

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        try:
            response = self.client.recall(
                self.bank_id,
                query=build_recall_query(incident),
                types=["world", "experience", "observation"],
                max_tokens=4096,
                budget="mid",
                include_source_facts=True,
                tags=["org:demo", f"service:{incident.service}", "env:prod"],
                tags_match="any_strict",
            )
            return self._map_recall_response(response)
        except Exception as exc:
            raise MemoryUnavailable("Hindsight recall failed") from exc

    def retain(self, doc: MemoryDocument) -> str:
        try:
            response = self.client.retain(
                self.bank_id,
                content=doc.content,
                timestamp=doc.timestamp,
                document_id=doc.document_id,
                metadata=doc.metadata,
                tags=doc.tags,
                retain_async=False,
            )
            return doc.document_id
        except Exception as exc:
            raise MemoryUnavailable("Hindsight retain failed") from exc

    def list_memories(self, incident_id: str | None) -> list[MemoryEvidence]:
        try:
            response = self.client.list_memories(self.bank_id, document_id=incident_id, limit=100) if incident_id else self.client.list_memories(self.bank_id, limit=100)
            return [self._map_fact(item) for item in self._response_items(response)]
        except Exception as exc:
            raise MemoryUnavailable("Hindsight list_memories failed") from exc

    def close(self) -> None:
        """Close the verified synchronous SDK client."""
        self.client.close()

    def reset(self) -> None:
        if self.golden_bank_id == self.demo_bank_id or self.demo_bank_id == "scar-tissue-golden":
            raise MemoryUnavailable("refusing to delete or overwrite golden bank")
        try:
            self.client.delete_bank(self.demo_bank_id)
            self.client.clone_bank(self.golden_bank_id, self.demo_bank_id, include_data=True, include_bank_config=True, include_history=False)
        except Exception as exc:
            raise MemoryUnavailable("Hindsight reset failed") from exc
