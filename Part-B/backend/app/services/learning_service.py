"""Persist the intent before retaining. Retries use the original identity and event time."""
import importlib.util
import json
import uuid
from datetime import timezone
from pathlib import Path
from threading import Lock

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.contracts import IdempotencyConflict, Incident, MemoryDocument, MemoryUnavailable
from app.models.database import LearningRecord, utc_now


def _load_renderers():
    # Load just the dependency-free renderer, never import the other package named app.
    path = Path(__file__).resolve().parents[4] / "Part-A/backend/app/rendering/renderers.py"
    spec = importlib.util.spec_from_file_location("scartissue_renderers", path)
    if not spec or not spec.loader:
        raise ImportError("Part A renderers unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


renderers = _load_renderers()
# Serialize duplicate clicks in the single-process demo without blocking unrelated keys.
_locks = [Lock() for _ in range(64)]


def scope_filter(scope):
    provider, bank = scope
    exact = and_(LearningRecord.memory_provider == provider, LearningRecord.memory_bank_id == bank)
    if provider in {"fake", "hindsight_offline"}:
        # Older versions had only local transports. Preserve that uncertainty.
        return or_(exact, and_(LearningRecord.memory_provider == "legacy_local",
                               LearningRecord.memory_bank_id.is_(None)))
    return exact


def document_for(record: LearningRecord, incident: Incident) -> MemoryDocument:
    payload = json.loads(record.content_json)
    fields = {**payload, "incident_id": record.incident_id, f"{record.kind}_id": record.id}
    if record.kind == "correction":
        text = renderers.render_correction(fields)
    else:
        text = renderers.render_resolution({
            **fields, "action": payload["action_taken"], "confirmed_root_cause": payload["root_cause"]
        })
    # SQLite returns naive timestamps for UTC columns.
    timestamp = record.created_at.replace(tzinfo=timezone.utc).isoformat()
    if record.kind == "resolution" and incident.resolved_at:
        timestamp = incident.resolved_at
    return MemoryDocument(
        document_id=f"incident:{record.incident_id}:{record.kind}:{record.id}",
        content=f"Service: {incident.service}\n{text}",
        timestamp=timestamp,
        metadata={"incident_id": record.incident_id, "service": incident.service,
                  "environment": incident.environment, "record_kind": record.kind,
                  "severity": incident.severity},
        tags=["org:demo", f"service:{incident.service}", f"env:{incident.environment}"],
    )


def submit_learning(session: Session, memory, incident: Incident, request, kind: str) -> LearningRecord:
    provider, bank = memory.scope
    key = request.idempotency_key
    if len(key.strip()) < 8:
        raise ValueError("Invalid idempotency key")
    content = request.model_dump(mode="json")
    with _locks[hash(key) % len(_locks)]:
        lookup = select(LearningRecord).where(LearningRecord.idempotency_key == key)
        record = session.exec(lookup).first()
        if record is None:
            record = LearningRecord(id=uuid.uuid4().hex, incident_id=incident.incident_id,
                                    kind=kind, content_json=json.dumps(content), idempotency_key=key,
                                    memory_provider=provider, memory_bank_id=bank)
            record.memory_document_json = document_for(record, incident).model_dump_json()
            session.add(record)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                record = session.exec(lookup).first()
                if record is None:
                    raise
        if (record.incident_id != incident.incident_id or record.kind != kind
                or json.loads(record.content_json) != content):
            raise IdempotencyConflict("Key already used for another submission")
        legacy = (record.memory_provider == "legacy_local" and record.memory_bank_id is None
                  and provider in {"fake", "hindsight_offline"})
        if not legacy and (record.memory_provider, record.memory_bank_id) != (provider, bank):
            raise IdempotencyConflict("Key belongs to another memory destination")
        if record.memory_status == "retained":
            return record
        if legacy:
            record.memory_provider, record.memory_bank_id = provider, bank
        if record.memory_document_json is None:
            record.memory_document_json = document_for(record, incident).model_dump_json()
        document = MemoryDocument.model_validate_json(record.memory_document_json)
        record.memory_status = "pending"
        record.updated_at = utc_now()
        session.add(record)
        session.commit()
        try:
            if memory.retain(document) != document.document_id:
                raise MemoryUnavailable("Document identity not confirmed")
        except Exception as exc:
            session.refresh(record)
            if record.memory_status != "retained":
                record.memory_status = "failed"
                record.updated_at = utc_now()
                session.add(record)
                session.commit()
            raise MemoryUnavailable("Retention failed") from exc
        record.memory_status = "retained"
        record.hindsight_document_id = document.document_id
        record.updated_at = utc_now()
        session.add(record)
        session.commit()
        session.refresh(record)
        return record
