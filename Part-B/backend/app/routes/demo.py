from fastapi import APIRouter, HTTPException
from sqlmodel import SQLModel, Session

from app.database import engine
from app.services.diagnosis_service import FakeMemoryService, memory_service
from app.services.offline_hindsight import OfflineHindsightMemory

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/reset")
def reset():
    if not isinstance(memory_service, (FakeMemoryService, OfflineHindsightMemory)):
        raise HTTPException(409, detail={"code": "RESET_DISABLED",
                                        "message": "Reset requires a local demo."})
    with Session(engine) as session:
        for table in reversed(SQLModel.metadata.sorted_tables):
            session.exec(table.delete())
        session.commit()
    memory_service.reset()
    return {"status": "reset"}
