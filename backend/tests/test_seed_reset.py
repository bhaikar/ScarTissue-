from __future__ import annotations

import importlib.util
import json
import os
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


def test_reset_twice_has_same_state(tmp_path):
    seed = load("seed_for_reset", "seed.py")
    reset = load("reset_twice", "reset_memory.py")
    seed.RESULTS = tmp_path / "seed.json"
    reset.RESULTS = tmp_path / "reset.json"
    fake = FakeClient()
    seed.run(fake, live=True)
    reset.run(fake, live=True, yes_delete=True)
    first_state = list(fake.state["demo"])
    reset.run(fake, live=True, yes_delete=True)
    assert fake.state["demo"] == first_state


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
