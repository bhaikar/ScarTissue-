"""Repeat the synthetic reset experiment without targeting either shared bank."""
import argparse
import json
import os
import time
import uuid
from types import SimpleNamespace

from dotenv import load_dotenv

from app.history import seed_documents
from app.integrations.bank_reset import baseline, manifest, wait_for_clone
from scripts.live_gate import Hindsight, MISSION, RESULTS, RETAIN_MISSION, SCRIPT_ROOT

MAX_OPERATIONS = 16


def verify_reset(client, report, *, delay=15):
    source = "scar-tissue-phase2-base-" + uuid.uuid4().hex
    target = "scar-tissue-phase2-copy-" + uuid.uuid4().hex
    owned = set()
    report.update(stage="disposable_reset", operations=[], verified_clones=0,
                  reuse_delay_seconds=delay, statuses=[], elapsed_ms=[])

    def count(label):
        if len(report["operations"]) >= MAX_OPERATIONS:
            raise RuntimeError("Operation limit exceeded")
        report["operations"].append(label)

    async def listing(*args, **kwargs):
        count("list_documents")
        return await client.documents.list_documents(*args, **kwargs)

    async def status(*args, **kwargs):
        count("get_operation_status")
        result = await client.operations.get_operation_status(*args, **kwargs)
        report["statuses"].append(result.status)
        return result

    view = SimpleNamespace(documents=SimpleNamespace(list_documents=listing),
                           operations=SimpleNamespace(get_operation_status=status))

    def discard(bank):
        if bank not in owned or bank not in (source, target):
            raise ValueError("Unknown temporary bank")
        count("delete_temporary_copy" if bank == target else "delete_temporary_source")
        if client.delete_bank(bank).success is not True:
            raise RuntimeError("Temporary bank deletion was not confirmed")
        owned.remove(bank)

    try:
        count("create_temporary_source")
        client.create_bank(source, mission=MISSION, retain_mission=RETAIN_MISSION)
        owned.add(source)
        count("retain_batch")
        items = [d.model_dump(mode="json") for d in seed_documents()]
        result = client.retain_batch(source, items=items, retain_async=False)
        if not result.success or result.items_count != len(items) or result.bank_id != source:
            raise RuntimeError("Seed failed")
        expected = baseline(view, source)
        report["baseline_documents"] = len(expected)
        for index in range(2):
            started = time.monotonic()
            count("clone_bank")
            operation = client.clone_bank(source, target, include_data=True,
                                          include_bank_config=True, include_history=False)
            if not operation:
                raise RuntimeError("Missing clone operation")
            owned.add(target)
            wait_for_clone(view, source, target, operation, expected, polls=2, interval=5)
            report["verified_clones"] += 1
            report["elapsed_ms"].append(round((time.monotonic() - started) * 1000))
            if index == 0:
                count("retain_marker")
                result = client.retain(target, document_id="phase2:marker",
                                       content="Synthetic marker. Discard on reset.", retain_async=False)
                if not result.success or result.bank_id != target:
                    raise RuntimeError("Marker retention failed")
                changed = manifest(view, target)
                if set(changed) != set(expected) | {"phase2:marker"}:
                    raise RuntimeError("Marker absent")
                report["modified_documents"] = len(changed)
                discard(target)
                time.sleep(delay)
    finally:
        try:
            if target in owned:
                discard(target)
        finally:
            try:
                if source in owned:
                    discard(source)
            finally:
                report.update(calls=len(report["operations"]), cleanup_complete=not owned)
                if owned:
                    report["unconfirmed_cleanup"] = sorted(owned)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes-delete-temporary", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print(f"Dry run. Two temporary banks, two clones and cleanup. Up to {MAX_OPERATIONS} operations.")
        return 0
    if not args.yes_delete_temporary:
        parser.error("Live use requires --yes-delete-temporary")
    load_dotenv(SCRIPT_ROOT / ".env", override=False)
    client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"],
                       timeout=90, max_attempts=1)
    report = {}
    try:
        verify_reset(client, report)
    except Exception as exc:
        report.update(error_type=type(exc).__name__, provider_status=getattr(exc, "status", None))
        return 2
    finally:
        client.close()
        data = json.dumps(report, indent=2)
        (RESULTS / "reset_latest.json").write_text(data + "\n", encoding="utf-8")
        print(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
