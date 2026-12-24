from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.contracts import (
    CorrectionRequest, IdempotencyConflict, MemoryUnavailable, PreventiveRule, ResolutionRequest,
)
from app.database import engine
from app.models.database import LearningRecord, RuleRecord
from app.services.diagnosis_service import load_incidents, memory_service
from app.services.learning_service import submit_learning
from app.services.prevention_service import create_rule

router = APIRouter(prefix="/api/incidents/{incident_id}", tags=["learning"])


def get_incident(incident_id: str):
    incident = next((x for x in load_incidents() if x.incident_id == incident_id), None)
    if incident is None:
        raise HTTPException(status_code=404, detail={"code": "INCIDENT_NOT_FOUND", "message": "Incident not found"})
    return incident


def _submit(incident_id, request, kind):
    incident = get_incident(incident_id)
    with Session(engine) as session:
        try:
            record = submit_learning(session, memory_service, incident, request, kind)
        except IdempotencyConflict:
            raise HTTPException(409, detail={"code": "IDEMPOTENCY_CONFLICT",
                "message": "This key was used for a different submission."}) from None
        except ValueError:
            raise HTTPException(422, detail={"code": "INVALID_LESSON",
                "message": "Provide nonblank learning fields and evidence."}) from None
        except MemoryUnavailable:
            raise HTTPException(503, detail={"code": "MEMORY_UNAVAILABLE", "retryable": True,
                "message": "Retention failed. Retry the saved record."}) from None
        response = {"learning_record_id": record.id, "memory_status": record.memory_status,
                    "hindsight_document_id": record.hindsight_document_id}
        if kind == "resolution":
            response["proposed_rule"] = None
            if request.proposed_rule and request.outcome == "succeeded":
                proposal = PreventiveRule(
                    rule_id=f"CHK-{incident_id}-{record.id}",
                    name="Engineer-proposed preventive check",
                    description="Proposed from a verified incident resolution.",
                    expression=request.proposed_rule, source_incident_ids=[incident_id],
                )
                try:
                    response["proposed_rule"] = create_rule(session, proposal)
                except IntegrityError:
                    # A concurrent successful replay may have inserted this proposal.
                    session.rollback()
                    existing = session.get(RuleRecord, proposal.rule_id)
                    if not existing:
                        raise
                    response["proposed_rule"] = PreventiveRule.model_validate_json(existing.payload_json)
        return response


@router.post("/corrections")
def correction(incident_id: str, request: CorrectionRequest):
    return _submit(incident_id, request, "correction")


@router.post("/resolution")
def resolution(incident_id: str, request: ResolutionRequest):
    return _submit(incident_id, request, "resolution")


@router.post("/learning-records/{record_id}/retry")
def retry(incident_id: str, record_id: str):
    with Session(engine) as session:
        record = session.get(LearningRecord, record_id)
        if not record or record.incident_id != incident_id:
            raise HTTPException(404, detail={"code": "LEARNING_NOT_FOUND",
                                             "message": "Learning record not found."})
        kind = record.kind
        schema = CorrectionRequest if kind == "correction" else ResolutionRequest
        request = schema.model_validate_json(record.content_json)
    return _submit(incident_id, request, kind)


@router.get("/learning-records")
def learning_records(incident_id: str):
    get_incident(incident_id)
    with Session(engine) as session:
        return session.exec(select(LearningRecord).where(
            LearningRecord.incident_id == incident_id
        ).order_by(LearningRecord.created_at.desc())).all()
