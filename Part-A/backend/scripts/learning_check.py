"""Compare an identical sibling incident before and after two verified writes."""
import argparse
import asyncio
import json
import os
import time
import uuid

from app.contracts import Incident, MemoryMode, MemoryUnavailable
from app.history import FIXTURES
from app.integrations.hindsight_memory import HindsightMemoryService
from app.integrations.llm_client import GroqDiagnosisClient
from app.rendering.learning import learning_document, retain_lesson
from app.services.diagnosis_service import DiagnosisService
from scripts.live_gate import Hindsight, MISSION, RETAIN_MISSION, RESULTS, SCRIPT_ROOT, load_dotenv


def scenario():
    rows = json.loads(FIXTURES.read_text(encoding="utf-8"))["incidents"]
    source = Incident.model_validate(next(r for r in rows if r["incident_id"] == "INC-103"))
    sibling = Incident(
        incident_id="INC-105", service="orders-worker", environment="prod",
        severity="high", started_at="2026-01-14T10:00:00Z",
        symptoms=["timeouts", "retries", "slow order updates"], metrics={"retry_attempts": 8},
        deployment={"id": "deploy-905", "change": "shared orders query optimization"},
        logs="timeouts began\nretry count rose\nslow order updates",
    )
    conditions = dict(applicability_conditions=source.applicability_conditions,
                      contradiction_conditions=source.contradiction_conditions)
    correction = learning_document(source, "correction", "001", {
        "wrong_hypothesis": "Retry tuning will fix timeouts after the orders query optimization",
        "corrected_fact": "The orders query suffered lock contention. Check lock waits first.",
        "supporting_evidence": ["Tuning retries failed. Timeouts remained until the lock index fix."],
        "engineer_confidence": "high", "supersedes": True, **conditions,
    }, recorded_at="2026-01-12T11:00:00Z")
    success = next(a for a in source.attempts if a["outcome"] == "SUCCEEDED")
    resolution = learning_document(source, "resolution", "001", {
        "root_cause": source.confirmed_root_cause, "outcome": "succeeded",
        "action_taken": success["action"], "verification_evidence": [success["verification"]],
        **conditions,
    }, recorded_at=source.resolved_at)
    return sibling, correction, resolution


def compare(memory, model, report, pause=0):
    target, correction, resolution = scenario()
    service = DiagnosisService(memory, model)
    report.update(target=target.model_dump(exclude_defaults=True), stages={}, writes=[])
    for stage, doc in (("before", None), ("corrected", correction), ("resolved", resolution)):
        if doc:
            report["writes"].append(retain_lesson(memory, doc))
            time.sleep(pause)
        result = service.diagnose(target, MemoryMode.on)
        report["stages"][stage] = result.model_dump(mode="json")
        if result.validation_status != "valid":
            raise ValueError("Citation validation failed")
    stages = report["stages"]
    before, corrected, resolved = (stages[key] for key in ("before", "corrected", "resolved"))

    def referenced(row, document):
        return any(f["document_id"] == document.document_id for f in row["memory_evidence"])

    def cites(row):
        return any("INC-103" in h["supporting_incident_ids"] for h in row["output"]["hypotheses"])

    def lock_hypothesis(row):
        return any("lock" in h["cause"].lower() for h in row["output"]["hypotheses"])

    report["checks"] = {
        "same_model": len({s["model_id"] for s in stages.values()}) == 1,
        "empty_baseline": not before["memory_evidence"],
        "correction_recalled": referenced(corrected, correction),
        "correction_cited": cites(corrected),
        "resolution_recalled": referenced(resolved, resolution),
        "source_cited_after_resolution": cites(resolved),
        "new_lock_hypothesis": not lock_hypothesis(before) and lock_hypothesis(resolved),
    }
    return all(report["checks"].values())


def run(client, model, report, pause):
    name = "scar-tissue-learning-" + uuid.uuid4().hex
    report.update(operations=[], cleanup_complete=False)

    def call(label, fn, *args, **kwargs):
        report["operations"].append(label)
        return fn(*args, **kwargs)

    class Memory:
        def __init__(self):
            self.adapter = HindsightMemoryService(client, bank_id=name)

        def recall(self, incident):
            return call("recall", self.adapter.recall, incident)

        def retain(self, doc):
            return call("retain", self.adapter.retain, doc)

    call("create_bank", client.create_bank, name, mission=MISSION, retain_mission=RETAIN_MISSION)
    try:
        passed = compare(Memory(), model, report, pause)
        page = call("list_documents", asyncio.get_event_loop().run_until_complete,
                    client.documents.list_documents(name, limit=3, _request_timeout=20))
        report["documents"] = sorted(item.id for item in page.items)
        return passed and page.total == 2 and report["documents"] == sorted(report["writes"])
    finally:
        report["cleanup_complete"] = call("delete_bank", client.delete_bank, name).success
        if not report["cleanup_complete"]:
            report["unconfirmed_bank"] = name
            raise MemoryUnavailable("Temporary cleanup not confirmed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes-delete-temporary", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print("Dry run. INC-105 before, after correction and after resolution. "
              "Up to four Groq requests and eight Hindsight operations including cleanup.")
        return 0
    if not args.yes_delete_temporary:
        parser.error("Live use requires --yes-delete-temporary")
    load_dotenv(SCRIPT_ROOT / ".env", override=False)
    model = GroqDiagnosisClient(model="openai/gpt-oss-120b", max_retries=0)
    client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"],
                       timeout=60, max_attempts=1)
    report = {"live": True, "passed": False}
    try:
        report["passed"] = run(client, model, report, pause=32)
    except Exception as exc:
        cause = exc.__cause__ or exc
        report.update(error=type(exc).__name__,
                      status=getattr(cause, "status", getattr(cause, "status_code", None)))
    finally:
        model.client.close()
        client.close()
        report["groq_requests"] = model.requests
        (RESULTS / "learning_latest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        print({k: v for k, v in report.items() if k not in {"target", "stages"}})
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
