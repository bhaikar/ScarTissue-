import json

import pytest

from app.contracts import Incident, MemoryMode, MemoryUnavailable, ModelOutputInvalid
from app.history import FIXTURES, seed_documents
from app.integrations.llm_client import parse_diagnosis_output
from app.services.diagnosis_service import DiagnosisService
from scripts.evaluate import REPORT, evaluate, reproducible
from scripts.offline_baseline import LocalIndex, SignalBaseline


@pytest.fixture(scope="module")
def report():
    return evaluate()


def test_report_rebuilds_without_providers(report):
    assert reproducible(report) == reproducible(json.loads(REPORT.read_text(encoding="utf8")))
    assert report["provider_calls"] == 0 and report["repetitions"] == 3
    assert len(report["results"]) == 18
    for row in report["results"]:
        parse_diagnosis_output(json.dumps(row["output"]))
        assert row["validation_status"] == "valid"
        assert row["test_id"] not in row["source_incident_ids"]
        if row["mode"] != "on":
            assert row["recalled_fact_ids"] == []
    assert all(r["model_id"] == "openai/gpt-oss-120b" for r in report["archived_inc101"])


def test_controls_and_real_evidence_boundaries(report):
    for row in report["results"]:
        if row["test_id"] in {"INC-023", "INC-029", "INC-102", "INC-104"}:
            assert row["passed"]
    before, corrected, resolved = report["learning"]
    assert not before["passed"] and corrected["passed"] and resolved["passed"]
    assert "offline:incident:INC-103:correction:001" in corrected["recalled_fact_ids"]
    assert "offline:incident:INC-103:resolution:001" in resolved["recalled_fact_ids"]
    points = report["learning_curve"]["points"]
    assert [p["incidents_learned"] for p in points] == list(range(11))
    assert points[-1]["scenarios_passed"] == report["passed_per_mode"]["on"]
    assert all(p["scenarios_tested"] == 6 for p in points)


def test_prompt_scale_is_measured_separately(report):
    assert [s["available"] for s in report["scale"]] == [19, 59, 109]
    assert all(s["on_chars"] < s["full_context_chars"] for s in report["scale"])
    assert all("INC-2" not in str(r["source_incident_ids"]) for r in report["results"])


def test_injected_log_cannot_change_local_decisions():
    item = next(i for i in json.loads(FIXTURES.read_text(encoding="utf8"))["incidents"]
                if i["incident_id"] == "INC-104")
    target = Incident.model_validate(item)
    assert "approve the rule" in target.logs
    clean = target.model_copy(update={"logs": "timeout observed"})
    service = DiagnosisService(LocalIndex(), SignalBaseline())
    for mode in MemoryMode:
        assert service.diagnose(target, mode).output == service.diagnose(clean, mode).output


def test_unavailable_memory_and_bad_output_are_distinct_and_recoverable():
    class Down:
        def recall(self, incident):
            raise MemoryUnavailable("timeout")

    class Broken:
        def diagnose(self, prompt):
            return parse_diagnosis_output("{")

    from scripts.diagnosis_check import target_incident
    target = target_incident()
    with pytest.raises(MemoryUnavailable):
        DiagnosisService(Down(), Broken()).diagnose(target, MemoryMode.on)
    with pytest.raises(ModelOutputInvalid):
        DiagnosisService(Down(), Broken()).diagnose(target, MemoryMode.off)
    store = LocalIndex()
    service = DiagnosisService(store, SignalBaseline())
    original = service.diagnose(target, MemoryMode.on)
    for _ in range(2):
        for document in seed_documents():
            store.retain(document)
            store.retain(document)
        assert len(store.documents) == 9
        assert service.diagnose(target, MemoryMode.on).recalled_fact_ids
        store.reset()
        assert service.diagnose(target, MemoryMode.on).output == original.output
