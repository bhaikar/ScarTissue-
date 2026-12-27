"""Validate Part A's mapped Hindsight facts before exposing them to Part B."""
import re

from pydantic import TypeAdapter, ValidationError

from app.contracts import MemoryEvidence, MemoryUnavailable

_FACTS = TypeAdapter(list[MemoryEvidence])
_DOCUMENT = re.compile(
    r"(?:seed:(INC-[0-9]+):postmortem|incident:(INC-[0-9]+):(?:correction|resolution):[A-Za-z0-9_-]+)"
)


def linked_facts(rows, *, exclude_incident: str | None = None) -> list[MemoryEvidence]:
    """Keep complete links, including source facts expanded by Part A."""
    try:
        facts = _FACTS.validate_python(rows)
    except ValidationError:
        raise MemoryUnavailable("Malformed memory response") from None

    unique = {}
    for fact in facts:
        if not fact.fact_id.strip() or not fact.text.strip():
            raise MemoryUnavailable("Missing fact identity or text")
        if fact.fact_id in unique and unique[fact.fact_id] != fact:
            raise MemoryUnavailable("Conflicting memory fact identity")
        unique[fact.fact_id] = fact

    linked = []
    for fact in unique.values():
        # Observations can be unlinked summaries. Only their linked sources
        # may serve as evidence. Never infer provenance from free text.
        if fact.type == "observation" and not fact.document_id:
            continue
        match = _DOCUMENT.fullmatch(fact.document_id or "")
        if not match or (match[1] or match[2]) != fact.incident_id:
            raise MemoryUnavailable("Invalid memory document provenance")
        linked.append(fact)
    if facts and not linked:
        raise MemoryUnavailable("No linked source facts")
    return [f for f in linked if f.incident_id != exclude_incident]
