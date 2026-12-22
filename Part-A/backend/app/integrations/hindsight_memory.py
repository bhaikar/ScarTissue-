"""Synchronous boundary for the pinned Hindsight client."""
from __future__ import annotations

import re
from typing import Any

from hindsight_client import Hindsight

from app.contracts import Incident, MemoryDocument, MemoryEvidence, MemoryUnavailable
from app.services.memory_service import build_recall_query


def _data(value: Any) -> dict:
    return value if isinstance(value, dict) else value.model_dump(mode="json")


class HindsightMemoryService:
    def __init__(self, client: Hindsight, *, bank_id: str,
                 golden_bank_id: str = "scar-tissue-golden",
                 demo_bank_id: str = "scar-tissue-demo") -> None:
        self.client = client
        self.bank_id = bank_id
        self.golden_bank_id = golden_bank_id
        self.demo_bank_id = demo_bank_id

    @staticmethod
    def _incident_id(document_id: str | None, metadata: dict[str, Any]) -> str | None:
        match = re.match(r"(?:seed|incident):([^:]+):", document_id or "")
        value = metadata.get("incident_id")
        if match and value and match.group(1) != value:
            raise MemoryUnavailable("Mismatched document and incident IDs")
        return value or (match.group(1) if match else None)

    @classmethod
    def _map_fact(cls, fact: Any) -> MemoryEvidence:
        data = _data(fact)
        fact_id = data.get("id") or data.get("fact_id")
        if not fact_id or not isinstance(data.get("text"), str) or not data["text"].strip():
            raise MemoryUnavailable("Missing fact identity or content")
        document_id = data.get("document_id")
        return MemoryEvidence(
            fact_id=str(fact_id), document_id=document_id,
            incident_id=cls._incident_id(document_id, data.get("metadata") or {}),
            text=data["text"], type=data.get("type") or data.get("fact_type") or "unknown",
            occurred_start=data.get("occurred_start"), occurred_end=data.get("occurred_end"),
        )

    @staticmethod
    def _response_items(response: Any) -> list:
        data = _data(response)
        for key in ("results", "items", "facts", "memories"):
            if isinstance(data.get(key), list):
                return data[key]
        raise MemoryUnavailable("Unrecognized memory response")

    @classmethod
    def _map_recall_response(cls, response: Any) -> list[MemoryEvidence]:
        data = _data(response)
        sources = data.get("source_facts") or {}
        facts = {}
        for item in cls._response_items(data):
            fact = cls._map_fact(item)
            facts[fact.fact_id] = fact
            for ref in _data(item).get("source_fact_ids") or []:
                if ref in sources:
                    source = cls._map_fact(sources[ref])
                    if source.fact_id != ref:
                        raise MemoryUnavailable("Mismatched source fact ID")
                    facts[source.fact_id] = source
        return list(facts.values())

    def recall(self, incident: Incident) -> list[MemoryEvidence]:
        try:
            response = self.client.recall(
                self.bank_id, query=build_recall_query(incident),
                types=["world", "experience", "observation"],
                max_tokens=4096, budget="mid", include_source_facts=True,
                tags=["org:demo"], tags_match="all_strict",
            )
            return self._map_recall_response(response)
        except Exception as exc:
            raise MemoryUnavailable("Hindsight recall failed") from exc

    def retain(self, doc: MemoryDocument) -> str:
        try:
            response = self.client.retain(
                self.bank_id, content=doc.content, timestamp=doc.timestamp,
                document_id=doc.document_id, metadata=doc.metadata, tags=doc.tags,
                retain_async=False,
            )
            result = _data(response)
            if result.get("success") is not True or result.get("bank_id") != self.bank_id:
                raise MemoryUnavailable("Retention was not confirmed")
            if result.get("async") or result.get("var_async"):
                raise MemoryUnavailable("Retention is still pending")
            return doc.document_id
        except Exception as exc:
            raise MemoryUnavailable("Hindsight retain failed") from exc

    def list_memories(self, incident_id: str | None = None) -> list[MemoryEvidence]:
        # An incident may have a seed, several corrections and a resolution.
        # Filtering by document_id=incident_id would miss all of them.
        try:
            facts = []
            offset = 0
            while True:
                page = _data(self.client.list_memories(self.bank_id, limit=100, offset=offset))
                rows = self._response_items(page)
                facts.extend(self._map_fact(row) for row in rows)
                offset += len(rows)
                if offset >= page.get("total", offset):
                    break
                if not rows:
                    raise MemoryUnavailable("Incomplete memory listing")
            return [x for x in facts if incident_id is None or x.incident_id == incident_id]
        except Exception as exc:
            raise MemoryUnavailable("Hindsight list_memories failed") from exc

    def close(self) -> None:
        self.client.close()

    def reset(self) -> None:
        if self.golden_bank_id == self.demo_bank_id or self.demo_bank_id == "scar-tissue-golden":
            raise MemoryUnavailable("refusing to delete or overwrite golden bank")
        try:
            self.client.delete_bank(self.demo_bank_id)
            self.client.clone_bank(self.golden_bank_id, self.demo_bank_id,
                                   include_data=True, include_bank_config=True, include_history=False)
        except Exception as exc:
            raise MemoryUnavailable("Hindsight reset failed") from exc
