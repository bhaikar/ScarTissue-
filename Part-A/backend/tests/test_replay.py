import json
import sys

import pytest

from app.contracts import MemoryMode, ModelOutputInvalid, ModelUnavailable
from app.integrations.replay import RECORDING, ReplayService
from scripts.diagnose import main
from scripts.diagnosis_check import target_incident


@pytest.mark.parametrize("mode", list(MemoryMode))
def test_replay_revalidates_the_capture_without_network(mode):
    service = ReplayService()
    result = service.diagnose(target_incident(), mode)
    assert result == service.diagnose(target_incident(), mode)
    assert result.mode == mode and result.validation_status == "valid"
    assert bool(result.recalled_fact_ids) == (mode is MemoryMode.on)
    assert bool(result.source_incident_ids) == (mode is not MemoryMode.off)


def test_replay_refuses_changed_inputs_and_different_model():
    target = target_incident()
    with pytest.raises(ModelUnavailable):
        ReplayService(model="other").diagnose(target, MemoryMode.on)
    target.symptoms.append("Different observations")
    with pytest.raises(ModelUnavailable):
        ReplayService().diagnose(target, MemoryMode.on)
    target.incident_id = "INC-102"
    with pytest.raises(ModelUnavailable):
        ReplayService().diagnose(target, MemoryMode.on)


def test_replay_rejects_changed_provenance_and_unknown_citations(tmp_path):
    path = tmp_path / "capture.json"
    for key in ("source_incident_ids", "output", "memory_evidence"):
        recording = json.loads(RECORDING.read_text(encoding="utf8"))
        result = next(r["result"] for r in recording["records"] if r["result"]["mode"] == "on")
        if key == "output":
            result[key]["summary"] = "Unsupported INC-999"
        elif key == "memory_evidence":
            result[key][0]["text"] = "Changed retrieval"
        else:
            result[key].append("INC-999")
        path.write_text(json.dumps(recording), encoding="utf8")
        with pytest.raises((ModelOutputInvalid, ModelUnavailable)):
            ReplayService(path).diagnose(target_incident(), MemoryMode.on)


def test_cli_defaults_to_offline_and_rejects_conflicting_flags(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["diagnose"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["source"] == "replay"
    monkeypatch.setattr(sys, "argv", ["diagnose", "--live"])
    with pytest.raises(SystemExit):
        main()
