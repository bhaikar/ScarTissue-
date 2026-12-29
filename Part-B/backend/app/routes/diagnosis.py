import json
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from app.contracts import (
    CitationValidationFailed, DiagnosisResult, DiagnosisService, MemoryMode, MemoryService, MemoryUnavailable,
    ModelOutputInvalid, ModelUnavailable,
)
from app.database import engine, init_db
from app.models.database import DiagnosisRecord
from app.services.diagnosis_service import diagnosis_service, load_incidents

router = APIRouter(prefix="/api/incidents/{incident_id}", tags=["diagnosis"])


class DiagnosisRequest(BaseModel):
    mode: MemoryMode


def get_diagnosis_service():
    # A verification app may override this dependency without changing web defaults.
    return diagnosis_service


def validated_diagnosis(incident, mode: MemoryMode, service: DiagnosisService) -> DiagnosisResult:
    raw = service.diagnose(incident, mode)
    # Revalidate even a mutated model before saving anything.
    result = DiagnosisResult.model_validate(raw.model_dump() if isinstance(raw, DiagnosisResult) else raw)
    output = result.output
    if (result.mode != mode or result.validation_status != "valid" or not output.summary.strip()
            or not output.hypotheses or any(not h.cause.strip() for h in output.hypotheses)):
        raise ModelOutputInvalid()
    sources = set(result.source_incident_ids)
    facts = result.memory_evidence
    if mode == MemoryMode.on:
        if (sources != {e.incident_id for e in facts if e.incident_id}
                or set(result.recalled_fact_ids) != {e.fact_id for e in facts}):
            raise CitationValidationFailed()
    elif facts or result.recalled_fact_ids or (mode == MemoryMode.off and sources):
        raise CitationValidationFailed()
    allowed = sources | {incident.incident_id}
    if any(not allowed.issuperset(h.supporting_incident_ids) for h in output.hypotheses):
        raise CitationValidationFailed()
    return result


def diagnosis_error(status, code, message):
    return HTTPException(status_code=status, detail={
        "code": code, "message": message, "retryable": True,
    })


@router.post("/diagnoses")
def diagnose(incident_id: str, request: DiagnosisRequest,
             service: DiagnosisService = Depends(get_diagnosis_service)):
    incident = next((x for x in load_incidents() if x.incident_id == incident_id), None)
    if incident is None:
        raise HTTPException(status_code=404, detail={"code": "INCIDENT_NOT_FOUND", "message": "Incident not found"})
    try:
        result = validated_diagnosis(incident, request.mode, service)
    except MemoryUnavailable:
        raise diagnosis_error(503, "MEMORY_UNAVAILABLE", "Memory unavailable. Retry or use memory off.") from None
    except ModelUnavailable:
        raise diagnosis_error(503, "MODEL_UNAVAILABLE", "Diagnosis service unavailable. Please retry.") from None
    except CitationValidationFailed:
        raise diagnosis_error(502, "CITATION_VALIDATION_FAILED", "Unverified diagnosis sources. Please retry.") from None
    except (ModelOutputInvalid, ValidationError):
        raise diagnosis_error(502, "MODEL_OUTPUT_INVALID", "Incomplete diagnosis. Please retry.") from None
    diagnosis_id = uuid4().hex
    with Session(engine) as session:
        session.add(DiagnosisRecord(id=diagnosis_id, incident_id=incident_id, mode=request.mode.value, model_id=result.model_id, payload_json=result.model_dump_json()))
        session.commit()
    return {"diagnosis_id": diagnosis_id, "incident_id": incident_id, **result.model_dump(mode="json")}


@router.get("/diagnoses/{diagnosis_id}")
def get_diagnosis(incident_id: str, diagnosis_id: str):
    with Session(engine) as session:
        record = session.get(DiagnosisRecord, diagnosis_id)
    if not record or record.incident_id != incident_id:
        raise HTTPException(status_code=404, detail={"code": "DIAGNOSIS_NOT_FOUND", "message": "Diagnosis not found"})
    return {"diagnosis_id": record.id, "incident_id": record.incident_id, **json.loads(record.payload_json)}


def create_verification_app(memory: MemoryService, *, approved_model: str) -> FastAPI:
    """In-process verification only. Set a disposable DATABASE_URL before import."""
    from app.services.groq_diagnosis import GroqDiagnosisService

    service = GroqDiagnosisService(memory, approved_model=approved_model)
    init_db()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_diagnosis_service] = lambda: service
    return app
