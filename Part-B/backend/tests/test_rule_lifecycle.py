import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.database import engine
from app.main import app
from app.models.database import AuditRecord, DeploymentEvaluationRecord, RuleRecord

client = TestClient(app)
proposals = "/api/incidents/INC-017/preventive-rules"
rules = "/api/preventive-rules"
rule = rules + "/CHECK-01"
payload = {
    "rule_id": "CHECK-01", "name": "Limit retries", "source_incident_ids": ["INC-017"],
    "expression": {"all": [
        {"field": "retry_attempts", "operator": "gt", "value": 5},
        {"field": "retry_budget", "operator": "not_exists"},
    ]},
}


def setup_function():
    assert client.post("/api/demo/reset").is_success


def check(manifest):
    response = client.post("/api/deployments/evaluate", json={"deployment": manifest})
    assert response.is_success
    return response.json()


def propose():
    assert client.post(proposals, json=payload).json()["status"] == "proposed"


def status(value):
    return client.post(rule + "/status", json={"status": value, "actor": "Sam"})


@pytest.mark.parametrize("change", [
    {"status": "active"}, {"status": "disabled"}, {"status": "rejected"},
    {"approved_by": "someone"}, {"approved_at": "yesterday"}, {"approved": True},
    {"source_incident_ids": ["INC-024"]}, {"source_incident_ids": ["INC-017", "INC-999"]},
    {"name": "  "}, {"rule_id": "../bad"},
])
def test_creation_cannot_skip_approval_or_invent_provenance(change):
    assert client.post(proposals, json={**payload, **change}).status_code == 422
    assert client.get(rules).json() == []


@pytest.mark.parametrize("field,op,value", [
    ("retry_attempts", "eq", True), ("retry_attempts", "gt", "5"),
    ("service", "gt", 5), ("feature_flags.batch_retries", "eq", 1),
    ("retry_budget", "neq", None), ("service", "eq", " "),
])
def test_both_proposal_paths_reject_invalid_operands_before_writing(field, op, value):
    expression = {"all": [{"field": field, "operator": op, "value": value}]}
    assert client.post(proposals, json=dict(payload, expression=expression)).status_code == 422
    response = client.post("/api/incidents/INC-017/resolution", json={
        "root_cause": "Retry storm", "action_taken": "Rollback", "outcome": "succeeded",
        "idempotency_key": "invalid-rule", "verification_evidence": ["Recovered"],
        "proposed_rule": expression,
    })
    assert response.status_code == 422
    assert client.get("/api/incidents/INC-017/learning-records").json() == []


def test_preview_is_isolated_and_approval_is_persistent_and_audited():
    propose()
    propose()
    assert client.post(proposals, json=dict(payload, name="Other")).status_code == 409
    assert client.get(rules + "?incident_id=INC-024").json() == []
    rows = client.get("/api/deployments").json()
    report = client.post(rule + "/backtest").json()
    assert report["would_block"] == ["deploy-901", "deploy-search-015"]
    assert report["would_pass"] == ["deploy-safe-001"] and report["needs_review"] == []
    assert client.get(rules).json()[0]["status"] == "proposed"
    with Session(engine) as session:
        assert not session.exec(select(DeploymentEvaluationRecord)).all()
    assert all(check(row)["decision"] == "PASS" for row in rows)
    assert client.post(rule + "/approval", json={"approver": " "}).status_code == 422
    assert status("disabled").status_code == 409
    active = client.post(rule + "/approval", json={"approver": " Taylor "}).json()
    assert active["status"] == "active" and active["approved_by"] == "Taylor"
    assert active["approved_at"] and client.get(rules).json() == [active]
    assert status("rejected").status_code == 409
    assert client.post(rule + "/approval", json={"approver": "Sam"}).status_code == 409
    assert client.post(proposals, json=payload).json() == active
    for manifest, preview in zip(rows, report["results"], strict=True):
        result = check(manifest)
        assert result["decision"] == preview["decision"]
        if result["violations"]:
            assert result["violations"][0]["source_incident_ids"] == ["INC-017"]
    assert status("disabled").json()["status"] == "disabled"
    assert all(check(row)["decision"] == "PASS" for row in rows)
    with Session(engine) as session:
        events = session.exec(select(AuditRecord).order_by(AuditRecord.created_at)).all()
        assert [row.event for row in events] == [
            "rule.proposed", "rule.backtested", "rule.active", "rule.disabled"
        ]
        assert json.loads(events[-1].outcome)["actor"] == "Sam"
        assert len(session.exec(select(DeploymentEvaluationRecord)).all()) == 9


def test_rejection_is_terminal_and_unknown_ids_are_reported():
    assert client.post(rule + "/backtest").status_code == 404
    propose()
    assert status("rejected").json()["status"] == "rejected"
    assert client.post(rule + "/approval", json={"approver": "Sam"}).status_code == 409
    assert check({"retry_attempts": 20})["decision"] == "PASS"


def test_competing_reviews_have_one_winner():
    propose()
    with ThreadPoolExecutor(2) as pool:
        approval = pool.submit(client.post, rule + "/approval", json={"approver": "Taylor"})
        rejection = pool.submit(status, "rejected")
        assert sorted([approval.result().status_code, rejection.result().status_code]) == [200, 409]
    assert client.get(rules).json()[0]["status"] in {"active", "rejected"}


def test_legacy_active_row_without_approval_cannot_enforce():
    with Session(engine) as session:
        session.add(RuleRecord(rule_id=payload["rule_id"], status="active",
                               payload_json=json.dumps(dict(payload, status="active"))))
        session.commit()
    assert check({"retry_attempts": 20})["decision"] == "PASS"


def test_type_review_blocks_without_false_violation():
    propose()
    client.post(rule + "/approval", json={"approver": "Sam"})
    result = check({"retry_attempts": True})
    assert result["decision"] == "BLOCKED" and not result["violations"]
    assert result["needs_review"][0]["source_incident_ids"] == ["INC-017"]
