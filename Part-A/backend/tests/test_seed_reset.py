from __future__ import annotations

import importlib.util
import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from app.contracts import MemoryUnavailable
from app.integrations.bank_reset import DEMO, GOLDEN, wait_for_clone
from app.integrations.hindsight_memory import HindsightMemoryService
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


class FakeClient:
    def __init__(self):
        self.calls = []
        self.documents: dict[str, str] = {}
        self.state = {"golden": [], "demo": []}

    def retain(self, **kwargs):
        self.calls.append(("retain", kwargs["bank_id"], kwargs["document_id"]))
        self.documents[kwargs["document_id"]] = kwargs["content"]
        self.state["golden"].append(kwargs["document_id"]) if kwargs["document_id"] not in self.state["golden"] else None
        return kwargs["document_id"]

    def delete_bank(self, bank):
        self.calls.append(("delete_bank", bank))
        self.state["demo"] = []
        return SimpleNamespace(success=True)

    def clone_bank(self, source, target, **kwargs):
        self.calls.append(("clone_bank", source, target))
        self.state["demo"] = list(self.state["golden"])
        return target


def test_reset_refuses_golden_even_with_delete_confirmation():
    reset = load("reset_guard", "reset_memory.py")
    try:
        reset.run(FakeClient(), target="scar-tissue-golden", golden="scar-tissue-golden", live=True, yes_delete=True)
    except ValueError as exc:
        assert "scar-tissue-demo" in str(exc)
    else:
        raise AssertionError("golden target must be rejected")


def test_reset_refuses_other_target():
    reset = load("reset_target_guard", "reset_memory.py")
    try:
        reset.run(FakeClient(), target="other-bank", live=True, yes_delete=True)
    except ValueError as exc:
        assert "scar-tissue-demo" in str(exc)
    else:
        raise AssertionError("non-demo target must be rejected")


def test_seed_refuses_other_bank():
    seed = load("seed_guard", "seed.py")
    try:
        seed.run(FakeClient(), bank="other-bank", live=True)
    except ValueError as exc:
        assert "scar-tissue-golden" in str(exc)
    else:
        raise AssertionError("non-golden bank must be rejected")


def test_dry_runs_make_zero_fake_calls(tmp_path):
    seed = load("seed_dry", "seed.py")
    reset = load("reset_dry", "reset_memory.py")
    seed.RESULTS = tmp_path / "seed.json"
    reset.RESULTS = tmp_path / "reset.json"
    fake = FakeClient()
    assert seed.run(fake, live=False) == 0
    assert reset.run(fake, live=False) == 0
    assert fake.calls == []


def test_seed_twice_has_no_duplicate_document_ids(tmp_path):
    seed = load("seed_twice", "seed.py")
    seed.RESULTS = tmp_path / "seed.json"
    fake = FakeClient()
    seed.run(fake, live=True)
    first_ids = list(fake.state["golden"])
    seed.run(fake, live=True)
    assert fake.state["golden"] == first_ids
    assert len(fake.state["golden"]) == len(set(fake.state["golden"]))


def test_reset_twice_has_same_state(tmp_path, monkeypatch):
    monkeypatch.setattr("app.integrations.bank_reset.time.sleep", lambda _: None)
    seed = load("seed_for_reset", "seed.py")
    reset = load("reset_twice", "reset_memory.py")
    seed.RESULTS = tmp_path / "seed.json"
    reset.RESULTS = tmp_path / "reset.json"
    fake = FakeClient()
    seed.run(fake, live=True)
    async def listing(bank, **kwargs):
        docs = fake.state["golden" if bank == GOLDEN else "demo"]
        return SimpleNamespace(total=len(docs), items=[
            SimpleNamespace(id=key, content_hash="hash-" + key) for key in docs
        ])

    fake.banks = SimpleNamespace(list_banks=AsyncMock(return_value=SimpleNamespace(total=0, banks=[])))
    fake.documents = SimpleNamespace(list_documents=listing)
    status = AsyncMock(return_value=SimpleNamespace(status="completed"))
    fake.operations = SimpleNamespace(get_operation_status=status)
    reset.run(fake, live=True, yes_delete=True)
    first_state = list(fake.state["demo"])
    fake.state["demo"].append("test-marker")
    reset.run(fake, live=True, yes_delete=True)
    assert fake.state["demo"] == first_state
    assert len(first_state) == 9
    assert status.await_count == 2 and status.await_args.args[0] == GOLDEN
    assert json.loads(reset.RESULTS.read_text())["verified"] is True


def test_output_json_excludes_environment_values(tmp_path, monkeypatch):
    seed = load("seed_output", "seed.py")
    reset = load("reset_output", "reset_memory.py")
    seed.RESULTS = tmp_path / "seed.json"
    reset.RESULTS = tmp_path / "reset.json"
    secrets = {"HINDSIGHT_API_KEY": "test-hindsight-secret", "LLM_API_KEY": "test-llm-secret"}
    for key, value in secrets.items():
        monkeypatch.setenv(key, value)
    fake = FakeClient()
    seed.run(fake, live=False)
    reset.run(fake, live=False)
    text = seed.RESULTS.read_text(encoding="utf-8") + reset.RESULTS.read_text(encoding="utf-8")
    for value in secrets.values():
        assert value not in text


def test_adapter_requires_confirmation_and_exact_banks_before_delete():
    client = Mock()
    for config in (dict(bank_id=DEMO), dict(bank_id=GOLDEN, allow_demo_reset=True),
                   dict(bank_id="other", demo_bank_id="other", allow_demo_reset=True),
                   dict(bank_id=DEMO, golden_bank_id="other", allow_demo_reset=True)):
        with pytest.raises(MemoryUnavailable):
            HindsightMemoryService(client, **config).reset()
    client.delete_bank.assert_not_called()
    client.documents.list_documents = AsyncMock(return_value=SimpleNamespace(total=0, items=[]))
    with pytest.raises(MemoryUnavailable):
        HindsightMemoryService(client, bank_id=DEMO, allow_demo_reset=True).reset()
    client.delete_bank.assert_not_called()


@pytest.mark.parametrize("status", ["failed", "pending", "completed"])
def test_reset_fails_on_error_timeout_or_content_drift(status):
    client = Mock()
    client.operations.get_operation_status = AsyncMock(return_value=SimpleNamespace(status=status))
    client.documents.list_documents = AsyncMock(return_value=SimpleNamespace(
        total=1, items=[SimpleNamespace(id="doc", content_hash="changed")]
    ))
    with pytest.raises(MemoryUnavailable):
        wait_for_clone(client, GOLDEN, DEMO, "operation", {"doc": "original"}, polls=2, interval=0)
    assert client.operations.get_operation_status.await_count == (2 if status == "pending" else 1)


def test_clone_requires_confirmed_deletion(monkeypatch):
    monkeypatch.setattr("app.integrations.bank_reset.baseline", lambda *args: {"x": "hash"})
    client = Mock()
    client.delete_bank.return_value.success = False
    with pytest.raises(MemoryUnavailable, match="deletion"):
        HindsightMemoryService(client, bank_id=DEMO, allow_demo_reset=True).reset()
    client.clone_bank.assert_not_called()


def test_clone_failure_after_delete_stays_visible(monkeypatch):
    monkeypatch.setattr("app.integrations.bank_reset.baseline", lambda *args: {"x": "hash"})
    wait = Mock()
    monkeypatch.setattr("app.integrations.bank_reset.time.sleep", wait)
    client = Mock()
    client.delete_bank.return_value.success = True
    client.banks.list_banks = AsyncMock(return_value=SimpleNamespace(total=0, banks=[]))
    client.clone_bank.side_effect = RuntimeError("rejected")
    with pytest.raises(MemoryUnavailable, match="reset failed"):
        HindsightMemoryService(client, bank_id=DEMO, allow_demo_reset=True).reset()
    wait.assert_called_once_with(15)
    client.delete_bank.assert_called_once_with(DEMO)
    client.clone_bank.assert_called_once_with(
        GOLDEN, DEMO, include_data=True, include_bank_config=True, include_history=False
    )


@pytest.mark.parametrize("reuse_rejected", [True, False, "400", "stalled"])
def test_disposable_reset_count_and_cleanup(monkeypatch, reuse_rejected):
    from scripts.reset_check import MAX_OPERATIONS, verify_reset
    monkeypatch.setattr("time.sleep", lambda _: None)
    client, banks, report = Mock(), {}, {}
    client.create_bank.side_effect = lambda bank, **kw: SimpleNamespace(bank_id=bank)

    async def search(q, **kwargs):
        rows = [SimpleNamespace(bank_id=k) for k in banks if q in k]
        return SimpleNamespace(total=len(rows), banks=rows)

    client.banks.list_banks = search
    client.retain_batch.side_effect = lambda bank, items, **kw: (
        banks.update({bank: {d["document_id"]: "hash" for d in items}})
        or SimpleNamespace(success=True, bank_id=bank, items_count=len(items))
    )

    async def listing(bank, **kwargs):
        return SimpleNamespace(total=len(banks[bank]), items=[
            SimpleNamespace(id=k, content_hash=v) for k, v in banks[bank].items()
        ])

    def clone(source, target, **kwargs):
        if reuse_rejected == "400" and report["verified_clones"] and target.endswith("-copy"):
            exc = RuntimeError("reuse rejected")
            exc.status = 400
            raise exc
        if reuse_rejected is True and report["verified_clones"]:
            raise RuntimeError("reuse rejected")
        assert target not in banks
        banks[target] = dict(banks[source])
        return "operation"

    client.clone_bank.side_effect = clone
    client.documents.list_documents = listing
    client.operations.get_operation_status = AsyncMock(side_effect=[
        SimpleNamespace(status=s) for s in (["pending"] * 3 if reuse_rejected == "stalled" else ["pending", "completed"] * 2)
    ])
    client.retain.side_effect = lambda bank, document_id, **kw: (
        banks[bank].update({document_id: "marker"}) or SimpleNamespace(success=True, bank_id=bank)
    )
    client.delete_bank.side_effect = lambda bank: SimpleNamespace(success=bool(banks.pop(bank)))
    if reuse_rejected == "stalled":
        with pytest.raises(MemoryUnavailable, match="time"):
            verify_reset(client, report)
        assert report["verified_clones"] == 0
    elif reuse_rejected is True:
        with pytest.raises(RuntimeError, match="reuse rejected"):
            verify_reset(client, report)
        assert report["verified_clones"] == 1
    else:
        verify_reset(client, report)
        assert report["verified_clones"] == 2
        assert report["calls"] <= MAX_OPERATIONS
        assert report["same_id_verified"] is (reuse_rejected is False)
    assert report["cleanup_complete"] and not banks
    assert all(call.args[0].startswith("scartissue-reset-")
               for call in client.delete_bank.call_args_list)


def test_cleanup_reserve_and_persisted_attempt(tmp_path):
    from scripts.reset_check import Meter, MAX_OPERATIONS
    path = tmp_path / "journal"
    report = dict(calls=MAX_OPERATIONS - 4, operations=[], errors=[])
    with path.open("x") as stream:
        meter = Meter(report, stream)
        with pytest.raises(RuntimeError, match="limit"):
            meter.call("clone", pytest.fail)
        meter.cleanup = True
        meter.call("delete", lambda: None)
        assert json.loads(path.read_text().splitlines()[0])["pending"] == "delete"
        for _ in range(3):
            meter.call("cleanup", lambda: None)
        with pytest.raises(RuntimeError, match="limit"):
            meter.call("cleanup", pytest.fail)


def test_disposable_collision_never_deleted():
    from scripts.reset_check import verify_reset
    client = Mock()
    client.banks.list_banks = AsyncMock(return_value=SimpleNamespace(
        total=1, banks=[SimpleNamespace(bank_id="other")]))
    with pytest.raises(RuntimeError, match="already exists"):
        verify_reset(client, {})
    client.delete_bank.assert_not_called()
    client.create_bank.assert_not_called()


def test_visible_demo_blocks_clone(monkeypatch):
    monkeypatch.setattr("app.integrations.bank_reset.baseline", lambda *a: {"x": "hash"})
    monkeypatch.setattr("time.sleep", lambda _: None)
    client = Mock()
    client.delete_bank.return_value.success = True
    client.banks.list_banks = AsyncMock(return_value=SimpleNamespace(
        total=1, banks=[SimpleNamespace(bank_id=DEMO)]))
    with pytest.raises(MemoryUnavailable, match="visible"):
        HindsightMemoryService(client, bank_id=DEMO, allow_demo_reset=True).reset()
    client.clone_bank.assert_not_called()


def test_clone_rejects_source_drift():
    from app.integrations.bank_reset import clone_verified
    client = Mock()
    client.operations.get_operation_status = AsyncMock(return_value=SimpleNamespace(status="completed"))

    async def listing(bank, **kwargs):
        item = SimpleNamespace(id="doc", content_hash="changed" if bank == "source" else "original")
        return SimpleNamespace(total=1, items=[item])

    client.documents.list_documents = listing
    with pytest.raises(MemoryUnavailable, match="Source changed"):
        clone_verified(client, "source", "copy", {"doc": "original"}, interval=0)
    client.delete_bank.assert_not_called()


@pytest.mark.parametrize("hash_value", ["", "   ", None])
def test_manifest_rejects_missing_hash(hash_value):
    from app.integrations.bank_reset import manifest
    client = Mock()
    client.documents.list_documents = AsyncMock(return_value=SimpleNamespace(
        total=1, items=[SimpleNamespace(id="doc", content_hash=hash_value)]))
    with pytest.raises(MemoryUnavailable, match="Incomplete"):
        manifest(client, "source")
