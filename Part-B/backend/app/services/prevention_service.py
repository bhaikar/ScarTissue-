"""SQLite-backed rule lifecycle, dry runs and deployment decisions."""
import json
import re
import uuid
from pathlib import Path

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.contracts import IdempotencyConflict, InvalidStateTransition, PreventiveRule
from app.models.database import AuditRecord, DeploymentEvaluationRecord, RuleRecord, utc_now
from app.prevention.evaluator import evaluate_deployment
from app.prevention.schema import RuleExpression
from app.services.diagnosis_service import load_incidents

HISTORY = Path(__file__).resolve().parents[2] / "fixtures" / "deployments.json"


def deployment_history() -> list[dict]:
    rows = json.loads(HISTORY.read_text(encoding="utf8"))
    if not rows or len({row["deployment_id"] for row in rows}) != len(rows):
        raise ValueError("Deployment history requires unique IDs")
    return rows


def _audit(session, rule, event, actor, **details):
    session.add(AuditRecord(
        id=uuid.uuid4().hex, event=event, incident_id=rule.source_incident_ids[0],
        outcome=json.dumps({"rule_id": rule.rule_id, "actor": actor, "status": rule.status,
                            **details}), request_id=uuid.uuid4().hex,
    ))


def _decode(record: RuleRecord) -> PreventiveRule:
    rule = PreventiveRule.model_validate_json(record.payload_json)
    if rule.rule_id != record.rule_id or rule.status != record.status:
        raise InvalidStateTransition("Rule storage is inconsistent")
    return rule


def get_rule(session, rule_id):
    record = session.get(RuleRecord, rule_id)
    if record is None:
        raise KeyError(rule_id)
    return _decode(record)


def _same_proposal(record, proposed):
    stored = _decode(record)
    ignored = {"status", "approved_by", "approved_at"}
    if stored.model_dump(exclude=ignored) != proposed.model_dump(exclude=ignored):
        raise IdempotencyConflict("Rule ID already has a different proposal")
    return stored


def create_rule(session: Session, rule: PreventiveRule) -> PreventiveRule:
    if rule.status != "proposed" or rule.approved_by is not None or rule.approved_at is not None:
        raise ValueError("New rules must be proposed without approval metadata")
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,199}", rule.rule_id) or not rule.name.strip():
        raise ValueError("Provide a valid rule ID and name")
    known = {row.incident_id for row in load_incidents()}
    if set(rule.source_incident_ids) - known:
        raise ValueError("Every source incident must exist")
    RuleExpression.model_validate(rule.expression.model_dump())
    existing = session.get(RuleRecord, rule.rule_id)
    if existing:
        return _same_proposal(existing, rule)
    session.add(RuleRecord(rule_id=rule.rule_id, payload_json=rule.model_dump_json(), status="proposed"))
    _audit(session, rule, "rule.proposed", "engineer")
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.get(RuleRecord, rule.rule_id)
        if not existing:
            raise
        return _same_proposal(existing, rule)
    return rule


def list_rules(session: Session, active_only: bool = False) -> list[PreventiveRule]:
    statement = select(RuleRecord).order_by(RuleRecord.created_at.desc(), RuleRecord.rule_id)
    if active_only:
        statement = statement.where(RuleRecord.status == "active")
    return [_decode(row) for row in session.exec(statement)]


def backtest(rule: PreventiveRule) -> dict:
    """Evaluate a transient copy alone. Never activate or persist deployment decisions."""
    candidate = rule.model_copy(update={"status": "active"})
    report = {"rule_id": rule.rule_id, "status": "completed", "would_block": [],
              "would_pass": [], "needs_review": [], "results": []}
    for manifest in deployment_history():
        result = evaluate_deployment(manifest, [candidate])
        report["results"].append({"service": manifest.get("service"), **result})
        group = "would_pass" if result["decision"] == "PASS" else "would_block"
        report[group].append(result["deployment_id"])
        if result["needs_review"]:
            report["needs_review"].append(result["deployment_id"])
    return report


def _transition(session, rule_id, target, actor):
    actor = actor.strip()
    if not actor:
        raise ValueError("A named reviewer is required")
    rule = get_rule(session, rule_id)
    previous = rule.status
    if (previous, target) not in {
        ("proposed", "active"), ("proposed", "rejected"), ("active", "disabled"),
    }:
        raise InvalidStateTransition(f"Cannot change {previous} to {target}")

    changes = {"status": target}
    if target == "active":
        RuleExpression.model_validate(rule.expression.model_dump())
        if set(rule.source_incident_ids) - {row.incident_id for row in load_incidents()}:
            raise ValueError("Unknown rule source")
        report = backtest(rule)
        if report["needs_review"]:
            raise InvalidStateTransition("Resolve backtest type errors before approval")
        _audit(session, rule, "rule.backtested", actor, would_block=report["would_block"],
               would_pass=report["would_pass"])
        now = utc_now()
        rule.approved_at = now.isoformat()
        rule.approved_by = actor
        changes.update(approved_at=now, approved_by=actor)
    rule.status = target
    changes["payload_json"] = rule.model_dump_json()
    # Compare the previous state in SQL so two concurrent reviewers cannot both win.
    changed = session.execute(update(RuleRecord).where(
        RuleRecord.rule_id == rule_id, RuleRecord.status == previous,
    ).values(**changes))
    if changed.rowcount != 1:
        session.rollback()
        raise InvalidStateTransition("Rule changed during review. Refresh and try again.")
    _audit(session, rule, "rule." + target, actor)
    session.commit()
    return rule


def approve_rule(session: Session, rule_id: str, approver: str) -> PreventiveRule:
    return _transition(session, rule_id, "active", approver)


def update_rule_status(session: Session, rule_id: str, status: str, actor: str) -> PreventiveRule:
    if status not in {"rejected", "disabled"}:
        raise InvalidStateTransition("Use the approval endpoint to activate rules")
    return _transition(session, rule_id, status, actor)


def evaluate(session: Session, deployment: dict) -> dict:
    # Older databases can contain caller-created active rows without an approval.
    rows = session.exec(select(RuleRecord).where(RuleRecord.status == "active")
                        .order_by(RuleRecord.rule_id)).all()
    approved = []
    for row in rows:
        rule = _decode(row)
        if (row.approved_by and row.approved_by.strip() and row.approved_at
                and rule.approved_by == row.approved_by and rule.approved_at):
            approved.append(rule)
    result = evaluate_deployment(deployment, approved)
    session.add(DeploymentEvaluationRecord(
        id=uuid.uuid4().hex, deployment_id=str(result["deployment_id"]),
        decision=result["decision"], payload_json=json.dumps(result),
    ))
    session.commit()
    return result
