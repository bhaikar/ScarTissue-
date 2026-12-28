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


def verify(client, journal, engine):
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
            check_learning(memory, engine, journal)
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
    args = parser.parse_args()
    if not args.live:
        print("Offline preview. Live verification needs explicit approval for up to 10 Hindsight "
              "requests including cleanup of one new temporary bank. Zero Groq requests.")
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
            db = create_engine("sqlite:///" + (Path(tmp) / "verification.db").as_posix())
            try:
                SQLModel.metadata.create_all(db)
                with patch.dict(os.environ, HINDSIGHT_API_URL=url.rstrip("/"), HINDSIGHT_API_KEY=key), \
                        httpx.Client(base_url=url, headers={"Authorization": "Bearer " + key},
                                     timeout=18, follow_redirects=False, trust_env=False) as client:
                    verify(client, journal, db)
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
