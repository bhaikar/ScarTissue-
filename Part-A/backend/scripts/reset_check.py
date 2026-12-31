"""Two isolated clone checks. Never accept a caller-supplied bank name."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from dotenv import dotenv_values

from app.history import seed_documents
from app.integrations.bank_reset import baseline, clone_verified, manifest, matching_banks, require_absent
from scripts.live_gate import Hindsight, MISSION, RETAIN_MISSION, SCRIPT_ROOT

MAX_OPERATIONS = 24


class Meter:
    """Count each SDK attempt, reserving three deletes and an absence check."""
    def __init__(self, report, journal):
        self.report = report
        self.journal = journal
        self.cleanup = False

    def save(self):
        if self.journal:
            print(json.dumps(self.report), file=self.journal, flush=True)
            os.fsync(self.journal.fileno())

    def start(self, label):
        if self.report["calls"] >= MAX_OPERATIONS - (0 if self.cleanup else 4):
            raise RuntimeError("Operation limit exceeded")
        self.report["operations"].append(label)
        self.report["calls"] += 1
        self.report["pending"] = label
        self.save()

    def finish(self, error=None):
        label = self.report.pop("pending")
        if error is not None:
            self.report["errors"].append(dict(operation=label, kind=type(error).__name__,
                                              status=getattr(error, "status", None)))
        self.save()

    def call(self, label, fn, *args, **kwargs):
        self.start(label)
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:
            self.finish(exc)
            raise
        self.finish()
        return result


class CheckedClient:
    def __init__(self, client, meter, owned):
        self.client = client
        self.meter = meter
        self.owned = owned
        self.documents = self.operations = self.banks = self

    async def read(self, label, fn, *args, **kwargs):
        self.meter.start(label)
        try:
            result = await fn(*args, **kwargs)
        except Exception as exc:
            self.meter.finish(exc)
            raise
        self.meter.finish()
        return result

    async def list_documents(self, *args, **kwargs):
        return await self.read("list_documents", self.client.documents.list_documents, *args, **kwargs)

    async def list_banks(self, *args, **kwargs):
        return await self.read("list_banks", self.client.banks.list_banks, *args, **kwargs)

    async def get_operation_status(self, *args, **kwargs):
        result = await self.read("get_operation_status", self.client.operations.get_operation_status,
                                 *args, **kwargs)
        self.meter.report["statuses"].append(result.status)
        return result

    def clone_bank(self, source, target, **kwargs):
        operation = self.meter.call("clone_bank", self.client.clone_bank, source, target, **kwargs)
        if operation:
            self.owned.add(target)
        return operation


def verify_reset(client, report, *, delay=15, journal=None):
    prefix = "scartissue-reset-" + uuid.uuid4().hex
    source, target, spare = (prefix + suffix for suffix in ("-base", "-copy", "-spare"))
    owned = set()
    report.update(stage="disposable_reset", prefix=prefix, operations=[], calls=0, errors=[],
                  verified_clones=0, reuse_delay_seconds=delay, statuses=[], elapsed_ms=[],
                  cleanup_complete=False, same_id_verified=False)
    meter = Meter(report, journal)
    view = CheckedClient(client, meter, owned)

    def discard(bank):
        if bank not in owned or bank not in (source, target, spare):
            raise ValueError("Unknown temporary bank")
        if meter.call("delete" + bank[len(prefix):], client.delete_bank, bank).success is not True:
            raise RuntimeError("Temporary bank deletion was not confirmed")
        owned.remove(bank)

    if matching_banks(view, prefix):
        raise RuntimeError("Temporary namespace already exists")
    try:
        profile = meter.call("create_source", client.create_bank, source, name=source,
                             mission=MISSION, retain_mission=RETAIN_MISSION)
        if profile.bank_id != source:
            raise RuntimeError("Unexpected source")
        owned.add(source)
        items = [d.model_dump(mode="json") for d in seed_documents()]
        result = meter.call("retain_batch", client.retain_batch, source, items=items, retain_async=False)
        if not result.success or result.items_count != len(items) or result.bank_id != source:
            raise RuntimeError("Seed failed")
        expected = baseline(view, source)
        report["baseline_documents"] = len(expected)
        report["manifest_sha256"] = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
        for index in range(2):
            started = time.monotonic()
            destination = target
            try:
                clone_verified(view, source, target, expected, polls=3, interval=5)
            except Exception as exc:
                # Only a rejected submission can trigger a separate fresh-ID experiment.
                if not (index and target not in owned and getattr(exc, "status", None) == 400
                        and report["operations"][-1] == "clone_bank"):
                    raise
                destination = spare
                report["fresh_id_fallback"] = True
                clone_verified(view, source, spare, expected, polls=3, interval=5)
            report["verified_clones"] += 1
            report["elapsed_ms"].append(round((time.monotonic() - started) * 1000))
            if index:
                report["same_id_verified"] = destination == target
            else:
                result = meter.call("retain_marker", client.retain, target, document_id="phase2:marker",
                                    content="Synthetic marker. Discard on reset.", retain_async=False)
                if not result.success or result.bank_id != target:
                    raise RuntimeError("Marker retention failed")
                changed = manifest(view, target)
                if "phase2:marker" not in changed or len(changed) != len(expected) + 1:
                    raise RuntimeError("Marker absent")
                report["modified_documents"] = len(changed)
                if baseline(view, source) != expected:
                    raise RuntimeError("Source no longer pristine")
                discard(target)
                time.sleep(delay)
                require_absent(view, target)
    finally:
        meter.cleanup = True
        for bank in (spare, target, source):
            if bank in owned:
                try:
                    discard(bank)
                except Exception as exc:
                    report.setdefault("cleanup_errors", []).append(type(exc).__name__)
        remaining = matching_banks(view, prefix)
        report["cleanup_complete"] = not remaining and not owned
        meter.save()
        if not report["cleanup_complete"]:
            raise RuntimeError("Temporary cleanup unconfirmed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--yes-delete-temporary", action="store_true")
    parser.add_argument("--journal", type=Path)
    args = parser.parse_args()
    if not args.live:
        print(f"Dry run. One temporary source, up to two temporary copies and cleanup. Up to {MAX_OPERATIONS} operations.")
        return 0
    if not args.yes_delete_temporary or not args.journal:
        parser.error("Live use requires --yes-delete-temporary and a new --journal path")
    config = dotenv_values(SCRIPT_ROOT / ".env", interpolate=False)
    url, key = (os.getenv(k) or config.get(k) or "" for k in ("HINDSIGHT_API_URL", "HINDSIGHT_API_KEY"))
    if not key.strip() or url.rstrip("/") not in {"https://api.hindsight.vectorize.io", "https://api.hindsight.ai"}:
        parser.error("Check Hindsight configuration")
    report = {}
    with args.journal.open("x", encoding="utf8") as journal, asyncio.Runner():
        client = Hindsight(url.rstrip("/"), key, timeout=90, max_attempts=1)
        try:
            verify_reset(client, report, journal=journal)
        except Exception as exc:
            report["error_type"] = type(exc).__name__
        finally:
            client.close()
            Meter(report, journal).save()
    print(json.dumps({k: v for k, v in report.items() if k != "prefix"}))
    return 0 if report["same_id_verified"] and report["cleanup_complete"] and "error_type" not in report else 2


if __name__ == "__main__":
    raise SystemExit(main())
