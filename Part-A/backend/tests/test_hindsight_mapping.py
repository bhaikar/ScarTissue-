from hindsight_client import RecallResponse
from app.integrations.hindsight_memory import HindsightMemoryService


def test_empty_recall_response_is_valid_empty_state():
    response = RecallResponse(results=[])
    assert HindsightMemoryService._map_recall_response(response) == []


def test_recall_response_maps_document_and_incident_ids():
    response = RecallResponse(results=[{"id": "fact-1", "text": "FAILED: pool worsened CPU", "type": "experience", "document_id": "seed:INC-017:postmortem", "metadata": {}}])
    mapped = HindsightMemoryService._map_recall_response(response)
    assert mapped[0].document_id == "seed:INC-017:postmortem"
    assert mapped[0].incident_id == "INC-017"
