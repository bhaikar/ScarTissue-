"""The one reviewed corpus for seeding and the full-context comparison."""
from pathlib import Path

from app.contracts import MemoryDocument
from app.fixture_schema import IncidentSet, RunbookSet
from app.rendering import render_postmortem

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "incidents.json"
HISTORY_IDS = frozenset({
    "INC-017", "INC-024", "INC-023", "INC-029", "INC-030",
    "INC-032", "INC-034", "INC-031", "INC-040",
})


def historical(path: Path = FIXTURES) -> list[dict]:
    records = IncidentSet.model_validate_json(path.read_bytes()).incidents
    if len({item.incident_id for item in records}) != len(records):
        raise ValueError("Duplicate fixture incident ID")
    return [item.model_dump() for item in records if item.incident_id in HISTORY_IDS]


def seed_documents(path: Path = FIXTURES) -> list[MemoryDocument]:
    records = historical(path)
    if path == FIXTURES and len(records) != len(HISTORY_IDS):
        raise ValueError("Missing reviewed historical incident")
    source = path.with_name("runbooks.json")
    books = RunbookSet.model_validate_json(source.read_bytes()).runbooks if source.exists() else []
    docs = []
    for item in records:
        incident_id = item["incident_id"]
        content = render_postmortem(item)
        for book in books:
            if incident_id in book.outcomes:
                content += f"\nRunbook {book.runbook_id} ({book.title}): {book.outcomes[incident_id]}"
        docs.append(MemoryDocument(
            document_id=f"seed:{incident_id}:postmortem",
            content=content,
            timestamp=item["resolved_at"],
            metadata={key: item[key] for key in ("incident_id", "service", "environment", "severity")}
            | {"record_kind": "postmortem"},
            tags=["org:demo", f"service:{item['service']}", f"env:{item['environment']}"],
        ))
    return docs
