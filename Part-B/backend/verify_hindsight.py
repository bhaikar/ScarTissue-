"""Standalone, opt-in Part B verification. No bank selection or web entry point."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import time
import uuid
from unittest.mock import patch

import httpx
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.database import LearningRecord
from app.prevention.schema import ResolutionRequest
from app.services.diagnosis_service import load_incidents
from app.services.learning_service import submit_learning
from app.services.live_hindsight import LiveHindsightMemory
from app.services.offline_hindsight import PART_A, PYTHON

LIMIT = 10
BANKS = "/v1/default/banks"


class VerificationError(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise VerificationError(reason)


class Journal:
    def __init__(self, stream):
        self.stream = stream
        self.calls = 0

    def save(self, event, **data):
        print(json.dumps(dict(event=event, attempts=self.calls, **data)), file=self.stream, flush=True)
        os.fsync(self.stream.fileno())

    def call(self, operation, invoke, *, cleanup=False):
        require(self.calls < (LIMIT if cleanup else LIMIT - 3), "request budget exhausted")
        self.calls += 1
        self.save("started", operation=operation)
        start = time.monotonic()
        try:
            result = invoke()
        except BaseException as exc:
            self.save("failed", operation=operation, error=type(exc).__name__,
                      status=exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None)
            raise
        self.save("returned", operation=operation, elapsed_ms=round(1000 * (time.monotonic() - start)))
        return result


class MeasuredMemory(LiveHindsightMemory):
    def __init__(self, bank, journal):
        super().__init__(approved_bank=bank)
        self.journal = journal

    def _request(self, operation, **payload):
        send = super()._request
        return self.journal.call(operation, lambda: send(operation, **payload))


def check_learning(memory, engine, journal):
    cases = {i.incident_id: i for i in load_incidents()}
    source, target = cases["INC-017"], cases["INC-101"]
    request = ResolutionRequest(
        idempotency_key="synthetic-resolution-017",
        action_taken="Disable batch retries and roll back the checkout deployment.",
        outcome="succeeded",
        root_cause="Payment retry amplification saturated the checkout database.",
        verification_evidence=["Checkout timeouts cleared after rollback and database load fell."],
        applicability_conditions=["Payment requests surged after a retry policy change."],
        contradiction_conditions=["Database lock waits dominate."],
    )
    require(memory.recall(target) == [], "unexpected baseline evidence")
    journal.save("empty_baseline")
    with Session(engine) as session:
        row = submit_learning(session, memory, source, request, "resolution")
        doc = row.hindsight_document_id
        require(row.memory_status == "retained" and doc == f"incident:INC-017:resolution:{row.id}"
                and (row.memory_provider, row.memory_bank_id) == memory.scope, "receipt mismatch")
    before = journal.calls
    with Session(engine) as session:
        replay = submit_learning(session, memory, source, request, "resolution")
        require(replay.hindsight_document_id == doc and journal.calls == before
                and len(session.exec(select(LearningRecord)).all()) == 1, "duplicate submission")
    journal.save("receipt_reused", document_sha256=hashlib.sha256(doc.encode()).hexdigest())
    listed = memory.list_memories(source.incident_id)
    recalled = memory.recall(target)

    def ids(facts):
        require(facts and all(f.incident_id == source.incident_id and f.document_id == doc
                              for f in facts), "missing or unrelated evidence")
        return {f.fact_id for f in facts}

    shared = ids(listed) & ids(recalled)
    require(shared, "no common source fact")
    journal.save("linked", listed=len(listed), recalled=len(recalled), shared=len(shared))
    return doc, ids(listed)


def compare_modes(memory, engine, journal, doc, listed_ids):
    from fastapi.testclient import TestClient
    from app import database
    from app.routes import diagnosis
    from app.services.groq_diagnosis import MODEL

    path = "/api/incidents/INC-101/diagnoses"
    valid = []
    # Both initialization and route sessions must use the disposable database.
    with patch.object(database, "engine", engine), patch.object(diagnosis, "engine", engine):
        app = diagnosis.create_verification_app(memory, approved_model=MODEL)
        with TestClient(app) as client:
            for mode in ("off", "on", "full_context"):
                journal.save("diagnosis_started", mode=mode, model=MODEL)
                before = journal.calls
                response = client.post(path, json={"mode": mode})
                if response.status_code != 200:
                    journal.save("diagnosis_failed", mode=mode, status=response.status_code,
                                 code=response.json()["detail"]["code"])
                    continue
                data = response.json()
                saved = client.get(path + "/" + data["diagnosis_id"])
                require(saved.status_code == 200 and saved.json() == data, "snapshot mismatch")
                require(data["mode"] == mode and data["model_id"] == MODEL
                        and data["validation_status"] == "valid", "unexpected diagnosis")
                sources = data["source_incident_ids"]
                facts = data["memory_evidence"]
                require(journal.calls - before == int(mode == "on"), "unexpected recall count")
                if mode == "on":
                    require(sources == ["INC-017"] and facts and all(
                        f["document_id"] == doc and f["fact_id"] in listed_ids for f in facts
                    ), "unexpected source evidence")
                else:
                    require(not facts and len(sources) == (9 if mode == "full_context" else 0),
                            "unexpected history")
                output = data["output"]
                cited = sorted({i for h in output["hypotheses"] for i in h["supporting_incident_ids"]})
                require(set(cited) <= set(sources), "unsupported hypothesis")
                journal.save("diagnosis_saved", mode=mode, sources=sources, fact_count=len(facts),
                             cited=cited, confidence=output["confidence"], latency_ms=data["latency_ms"],
                             summary=output["summary"], leading_cause=output["hypotheses"][0]["cause"])
                valid.append(mode)
    require(len(valid) == 3, "incomplete comparison")


def learning_cases():
    """Part B equivalents of Part A's learning_check scenario, verifier only."""
    from app.contracts import Incident

    source = Incident(incident_id="INC-103", service="orders", environment="prod",
                      severity="SEV2", started_at="2026-01-12T10:00:00Z",
                      summary="Orders timeouts after query optimization")
    target = Incident(
        incident_id="INC-105", service="orders-worker", environment="prod",
        severity="SEV2", started_at="2026-01-14T10:00:00Z", summary="Slow order updates",
        symptoms=["timeouts", "retries", "slow order updates"],
        metrics=[dict(name="retry_attempts", during=8)],
        deployment=dict(deployment_id="deploy-905", service="orders-worker",
                        change_summary="shared orders query optimization"),
        logs=[dict(timestamp=f"2026-01-14T10:0{i}:00Z", level="WARN", message=line)
              for i, line in enumerate(["timeouts began", "retry count rose", "slow order updates"])],
    )
    return source, target


def lock_signal(hypothesis):
    import re
    return bool(re.search(r"\b(?:locks?|locking|deadlocks?|locked)\b", hypothesis["cause"], re.I))


def check_correction(memory, engine, journal):
    from fastapi.testclient import TestClient
    from app import database
    from app.routes import diagnosis, learning
    from app.services.groq_diagnosis import MODEL

    source, target = learning_cases()
    path = "/api/incidents/INC-105/diagnoses"
    original = target.model_dump_json()
    journal.save("scenario", model=MODEL, target=target.model_dump(mode="json"),
                 criterion="New leading lock hypothesis citing INC-103")

    def diagnose(client, stage):
        require(target.model_dump_json() == original, "target changed")
        journal.save("diagnosis_started", stage=stage)
        response = client.post(path, json={"mode": "on"})
        if response.status_code != 200:
            journal.save("diagnosis_failed", stage=stage, status=response.status_code)
            raise VerificationError("diagnosis failed")
        data = response.json()
        require(data["model_id"] == MODEL and data["mode"] == "on"
                and data["validation_status"] == "valid" and data["incident_id"] == target.incident_id
                and client.get(path + "/" + data["diagnosis_id"]).json() == data, "invalid snapshot")
        output = data["output"]
        journal.save("snapshot", stage=stage, latency_ms=data["latency_ms"],
                     sources=data["source_incident_ids"], confidence=output["confidence"],
                     causes=[h["cause"] for h in output["hypotheses"]],
                     leading_citations=output["hypotheses"][0]["supporting_incident_ids"],
                     actions=[a["action"] for a in output["recommended_actions"]])
        return data

    # Route globals are scoped to this standalone process and restored on errors.
    with (patch.object(database, "engine", engine), patch.object(diagnosis, "engine", engine),
          patch.object(learning, "engine", engine), patch.object(learning, "memory_service", memory),
          patch.object(diagnosis, "load_incidents", return_value=[target]),
          patch.object(learning, "load_incidents", return_value=[source])):
        app = diagnosis.create_verification_app(memory, approved_model=MODEL)
        app.include_router(learning.router)
        with TestClient(app) as client:
            before = diagnose(client, "before")
            require(not before["memory_evidence"] and not before["source_incident_ids"], "nonempty baseline")
            correction = dict(
                idempotency_key="synthetic-correction-103",
                wrong_hypothesis="Retry tuning fixes timeouts after the orders query optimization.",
                corrected_fact="The shared orders query suffered lock contention. Check lock waits first.",
                supporting_evidence=["Tuning retries failed. Timeouts remained until the lock index fix."],
                engineer_confidence="high", supersedes=True,
            )
            response = client.post("/api/incidents/INC-103/corrections", json=correction)
            require(response.status_code == 200, "correction failed")
            receipt = response.json()
            doc = "incident:INC-103:correction:" + receipt["learning_record_id"]
            require(receipt["memory_status"] == "retained" and receipt["hindsight_document_id"] == doc
                    and (receipt["memory_provider"], receipt["memory_bank_id"]) == memory.scope,
                    "incorrect receipt")
            listed = memory.list_memories(source.incident_id)
            require(listed and all(f.document_id == doc for f in listed), "missing correction")
            ids = {f.fact_id for f in listed}
            journal.save("listed", facts=len(ids), document_sha256=hashlib.sha256(doc.encode()).hexdigest())
            after = diagnose(client, "after")
            require(client.get(path + "/" + before["diagnosis_id"]).json() == before
                    and after["diagnosis_id"] != before["diagnosis_id"], "baseline overwritten")
            facts = after["memory_evidence"]
            require(facts and after["source_incident_ids"] == ["INC-103"] and all(
                f["document_id"] == doc and f["fact_id"] in ids for f in facts
            ), "correction provenance failed")
            first = before["output"]["hypotheses"][0]
            last = after["output"]["hypotheses"][0]
            cited = source.incident_id in last["supporting_incident_ids"]
            journal.save("comparison", linked_facts=len(facts), cited=cited,
                         lock_before=lock_signal(first), lock_after=lock_signal(last),
                         improved=not lock_signal(first) and lock_signal(last) and cited)


def verify(client, journal, engine, *, compare=False, correction=False):
    bank = "scartissue-verify-" + uuid.uuid4().hex
    marker = "verification-" + uuid.uuid4().hex
    memory = MeasuredMemory(bank, journal)
    path = BANKS + "/" + bank
    journal.save("scope", bank=bank, marker=marker, limit=LIMIT)

    def lookup(label, cleanup=False):
        response = journal.call(label, lambda: client.get(BANKS, params={"q": bank}).raise_for_status(),
                                cleanup=cleanup)
        data = response.json()
        rows = data["banks"]
        require(isinstance(rows, list) and data["total"] == len(rows), "incomplete bank lookup")
        return rows

    require(not lookup("check_unused"), "bank already exists")
    owned = False
    try:
        response = journal.call("create", lambda: client.put(path, json={"name": marker}).raise_for_status())
        profile = response.json()
        owned = profile.get("bank_id") == bank and profile.get("name") == marker
        require(owned, "bank identity mismatch")
        with patch.dict(os.environ, SCARTISSUE_APPROVED_BANK=bank):
            if correction:
                check_correction(memory, engine, journal)
            else:
                doc, listed_ids = check_learning(memory, engine, journal)
                if compare:
                    compare_modes(memory, engine, journal, doc, listed_ids)
    finally:
        # Recover a lost creation response only if the unique name also matches.
        if not owned:
            matches = lookup("check_ownership", cleanup=True)
            owned = (len(matches) == 1 and matches[0].get("bank_id") == bank
                     and matches[0].get("name") == marker)
            if not owned:
                journal.save("ownership_unconfirmed", matches=len(matches))
        if owned:
            try:
                deleted = journal.call("delete", lambda: client.delete(path).raise_for_status(), cleanup=True)
                require(deleted.json().get("success") is True, "deletion unconfirmed")
            finally:
                require(not lookup("check_absent", cleanup=True), "bank still present")
                journal.save("absent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes-delete-temporary", action="store_true")
    parser.add_argument("--journal", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--compare-groq", action="store_true")
    modes.add_argument("--check-correction", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print("Offline preview. Live verification needs explicit approval for up to 10 Hindsight "
              "requests including cleanup of one new temporary bank."
              + (" Up to 4 Groq requests for INC-105." if args.check_correction else
                 " Up to 6 Groq requests." if args.compare_groq else " Zero Groq requests."))
        return 0
    if not args.yes_delete_temporary or not args.journal:
        parser.error("Live use requires --yes-delete-temporary and a new --journal path")
    logging.disable(logging.CRITICAL)
    try:
        from dotenv import dotenv_values

        config = dotenv_values(PART_A / ".env", interpolate=False)
        url, key = (os.environ.get(k) or config.get(k) or ""
                    for k in ("HINDSIGHT_API_URL", "HINDSIGHT_API_KEY"))
        require(PYTHON.is_file() and key.strip() and url.rstrip("/") in {
            "https://api.hindsight.vectorize.io", "https://api.hindsight.ai"
        }, "check Part A interpreter and Hindsight settings")
        with args.journal.open("x", encoding="utf-8") as stream, tempfile.TemporaryDirectory() as tmp:
            journal = Journal(stream)
            model_env = {}
            if args.compare_groq or args.check_correction:
                from app.services.groq_diagnosis import MODEL
                token = os.environ.get("LLM_API_KEY") or config.get("LLM_API_KEY")
                require(token and token.strip(), "missing model configuration")
                ledger = Path(str(args.journal.resolve()) + ".groq.jsonl")
                ledger.touch(exist_ok=False)
                model_env = dict(LLM_API_KEY=token, SCARTISSUE_APPROVED_MODEL=MODEL,
                                 SCARTISSUE_GROQ_JOURNAL=str(ledger))
            db = create_engine("sqlite:///" + (Path(tmp) / "verification.db").as_posix())
            try:
                SQLModel.metadata.create_all(db)
                with patch.dict(os.environ, HINDSIGHT_API_URL=url.rstrip("/"), HINDSIGHT_API_KEY=key, **model_env), \
                        httpx.Client(base_url=url, headers={"Authorization": "Bearer " + key},
                                     timeout=18, follow_redirects=False, trust_env=False) as client:
                    verify(client, journal, db, compare=args.compare_groq, correction=args.check_correction)
                journal.save("verified")
            finally:
                db.dispose()
        print(f"Verified with {journal.calls} Hindsight attempts. Cleanup confirmed.")
        return 0
    except Exception as exc:
        reason = str(exc) if isinstance(exc, VerificationError) else type(exc).__name__
        print(f"Verification stopped ({reason}). Review the local journal before any further action.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
