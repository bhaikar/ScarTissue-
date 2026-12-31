"""Verify the baseline before deleting demo and wait for asynchronous cloning."""
from __future__ import annotations

import asyncio
import time

from app.contracts import MemoryUnavailable
from app.history import seed_documents

GOLDEN = "scar-tissue-golden"
DEMO = "scar-tissue-demo"


def _run(method, *args, **kwargs):
    # Match the loop used by the synchronous Hindsight client and its HTTP session.
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    if loop.is_closed():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    if loop.is_running():
        raise MemoryUnavailable("Use the synchronous reset from a worker thread")
    return loop.run_until_complete(method(*args, **kwargs, _request_timeout=20))


def manifest(client, bank):
    page = _run(client.documents.list_documents, bank, limit=100)
    docs = {item.id: item.content_hash for item in page.items}
    if (not docs or len(docs) != page.total or len(docs) != len(page.items)
            or not all(isinstance(v, str) and v.strip() for v in docs.values()) or getattr(page, "total_is_estimate", False)):
        raise MemoryUnavailable("Incomplete document manifest")
    return docs


def baseline(client, bank):
    documents = manifest(client, bank)
    if set(documents) != {doc.document_id for doc in seed_documents()}:
        raise MemoryUnavailable("Source does not match the reviewed seed IDs")
    return documents


def wait_for_clone(client, source, target, operation, expected, *, polls=15, interval=2):
    if not operation:
        raise MemoryUnavailable("Missing clone operation ID")
    for _ in range(polls):
        time.sleep(interval)
        state = _run(client.operations.get_operation_status, source, operation)
        if state.status == "completed":
            if manifest(client, target) != expected:
                raise MemoryUnavailable("Cloned document hashes differ from baseline")
            return
        if state.status in {"failed", "cancelled", "canceled", "error"}:
            raise MemoryUnavailable("Bank clone failed")
    raise MemoryUnavailable("Clone completion was not confirmed in time")


def matching_banks(client, query):
    page = _run(client.banks.list_banks, q=query, limit=100)
    if len(page.banks) != page.total:
        raise MemoryUnavailable("Incomplete bank search")
    return [item.bank_id for item in page.banks]


def require_absent(client, target):
    if matching_banks(client, target):
        raise MemoryUnavailable("Bank name still visible after deletion")


def clone_verified(client, source, target, expected, *, polls=15, interval=2):
    operation = client.clone_bank(source, target, include_data=True,
                                  include_bank_config=True, include_history=False)
    wait_for_clone(client, source, target, operation, expected, polls=polls, interval=interval)
    if manifest(client, source) != expected:
        raise MemoryUnavailable("Source changed during clone")


def reset_demo(client, *, golden, target, confirmed):
    if not confirmed or golden != GOLDEN or target != DEMO:
        raise MemoryUnavailable("Only a confirmed golden-to-demo reset is allowed")
    try:
        expected = baseline(client, golden)
        try:
            deletion = client.delete_bank(target)
        except Exception as exc:
            if getattr(exc, "status", None) != 404:
                raise
        else:
            if deletion.success is not True:
                raise MemoryUnavailable("Demo deletion was not confirmed")
            time.sleep(15)
        require_absent(client, target)
        clone_verified(client, golden, target, expected)
    except MemoryUnavailable:
        raise
    except Exception as exc:
        raise MemoryUnavailable("Hindsight reset failed") from exc
