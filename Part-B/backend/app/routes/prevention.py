from contextlib import contextmanager

from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from app.contracts import (
    ApprovalRequest, DeploymentEvaluationRequest, IdempotencyConflict,
    InvalidStateTransition, RuleStatusRequest,
)
from app.database import engine
from app.prevention.schema import PreventiveRule
from app.services import prevention_service as service

router = APIRouter(prefix="/api", tags=["prevention"])


@contextmanager
def rule_session():
    try:
        with Session(engine) as session:
            yield session
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "RULE_NOT_FOUND", "message": "Rule not found"}) from exc
    except (InvalidStateTransition, IdempotencyConflict) as exc:
        code = "RULE_CONFLICT" if isinstance(exc, IdempotencyConflict) else "INVALID_STATE_TRANSITION"
        raise HTTPException(409, detail={"code": code, "message": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "VALIDATION_ERROR", "message": str(exc)}) from exc


@router.post("/incidents/{incident_id}/preventive-rules")
def propose_rule(incident_id: str, rule: PreventiveRule):
    with rule_session() as session:
        if incident_id not in rule.source_incident_ids:
            raise ValueError("Include the current incident in the source IDs")
        return service.create_rule(session, rule)


@router.get("/preventive-rules")
def rules(incident_id: str | None = None):
    with rule_session() as session:
        return [rule for rule in service.list_rules(session)
                if incident_id is None or incident_id in rule.source_incident_ids]


@router.post("/preventive-rules/{rule_id}/approval")
def approve(rule_id: str, request: ApprovalRequest):
    with rule_session() as session:
        return service.approve_rule(session, rule_id, request.approver)


@router.post("/preventive-rules/{rule_id}/status")
def change_status(rule_id: str, request: RuleStatusRequest):
    with rule_session() as session:
        return service.update_rule_status(session, rule_id, request.status, request.actor)


@router.post("/preventive-rules/{rule_id}/backtest")
def backtest(rule_id: str):
    with rule_session() as session:
        return service.backtest(service.get_rule(session, rule_id))


@router.get("/deployments")
def deployments():
    return service.deployment_history()


@router.post("/deployments/evaluate")
def deployment(request: DeploymentEvaluationRequest):
    with rule_session() as session:
        return service.evaluate(session, request.deployment)
