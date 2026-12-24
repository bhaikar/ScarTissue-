from fastapi import APIRouter, HTTPException

from app.contracts import MemoryUnavailable

from app.services.diagnosis_service import memory_service

router = APIRouter(prefix="/api/memories", tags=["memories"])


@router.get("")
def memories(incident_id: str | None = None):
    try:
        return memory_service.list_memories(incident_id)
    except MemoryUnavailable:
        raise HTTPException(503, detail={
            "code": "MEMORY_UNAVAILABLE", "message": "Memory unavailable. Please retry.",
            "retryable": True,
        }) from None
