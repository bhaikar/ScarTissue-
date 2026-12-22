import json
from pathlib import Path
from app.contracts import Incident
from app.services.memory_service import QUERY_CHAR_BUDGET, build_recall_query

ROOT = Path(__file__).resolve().parents[1]

def incidents():
    data = json.loads((ROOT / "fixtures/incidents.json").read_text(encoding="utf-8"))
    return {item["incident_id"]: Incident.model_validate(item) for item in data["incidents"]}

def test_queries_are_bounded_deterministic_and_signal_rich():
    all_incidents = incidents()
    for incident_id, signals in {"INC-101": ["checkout", "retry", "payment"], "INC-102": ["profile", "errors"], "INC-023": ["catalog", "lock"], "INC-029": ["identity", "TLS"]}.items():
        query = build_recall_query(all_incidents[incident_id])
        assert len(query) <= QUERY_CHAR_BUDGET
        assert query == build_recall_query(all_incidents[incident_id])
        assert all(signal.lower() in query.lower() for signal in signals)

def test_long_query_truncates_deterministically():
    incident = incidents()["INC-101"].model_copy(update={"symptoms": ["x" * 500] * 20})
    query = build_recall_query(incident)
    assert len(query) == QUERY_CHAR_BUDGET
    assert query.endswith("…")
