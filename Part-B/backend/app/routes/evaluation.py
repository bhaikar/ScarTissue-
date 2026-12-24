import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

router = APIRouter(prefix="/api/eval", tags=["evaluation"])
REPORT = Path(__file__).resolve().parents[4] / "Part-A/eval/results/offline_evaluation.json"


class CurvePoint(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    incidents_learned: int = Field(ge=0)
    scenarios_passed: int = Field(ge=0)
    scenarios_tested: int = Field(gt=0)


class LearningCurve(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["offline_simulation"]
    points: list[CurvePoint] = Field(min_length=2)

    @model_validator(mode="after")
    def check_series(self):
        previous = -1
        for point in self.points:
            if point.incidents_learned <= previous or point.scenarios_passed > point.scenarios_tested:
                raise ValueError("Invalid learning curve")
            previous = point.incidents_learned
        return self


@router.get("/learning-curve")
def learning_curve() -> LearningCurve:
    try:
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        return LearningCurve.model_validate(report["learning_curve"])
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValidationError):
        raise HTTPException(status_code=503, detail={
            "code": "EVALUATION_UNAVAILABLE",
            "message": "Offline evaluation unavailable. Check the saved report and retry.",
        }) from None
