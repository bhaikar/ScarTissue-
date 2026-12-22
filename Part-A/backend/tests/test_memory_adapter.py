from unittest.mock import Mock

import pytest

from app.contracts import MemoryUnavailable
from app.history import seed_documents
from app.integrations.hindsight_memory import HindsightMemoryService


def service():
    return HindsightMemoryService(Mock(), bank_id="unit")


def test_confirmation_required_for_identical_retain():
    store = service()
    doc = seed_documents()[0]
    store.client.retain.return_value = {"success": True, "bank_id": "unit", "async": False}
    assert store.retain(doc) == store.retain(doc) == doc.document_id
    first, second = store.client.retain.call_args_list
    assert first == second and first.kwargs["retain_async"] is False
    for bad in ({"success": False}, {"success": True, "bank_id": "other"},
                {"success": True, "bank_id": "unit", "async": True}, None):
        store.client.retain.return_value = bad
        with pytest.raises(MemoryUnavailable):
            store.retain(doc)


def test_listing_maps_items_and_follows_correction_pages():
    store = service()
    store.client.list_memories.side_effect = [
        {"items": [{"id": "1", "document_id": "seed:INC-024:postmortem",
                    "text": "orders"}], "total": 2},
        {"items": [{"id": "2", "document_id": "incident:INC-017:correction:001",
                    "fact_type": "experience", "text": "correction"}], "total": 2},
    ]
    fact, = store.list_memories("INC-017")
    assert fact.fact_id == "2" and fact.type == "experience"
    assert store.client.list_memories.call_args.kwargs["offset"] == 1


def test_sources_are_deduplicated_and_missing_ids_are_not_invented():
    store = service()
    fact = {"id": "src", "document_id": "seed:INC-017:postmortem", "text": "pool failed"}
    obs = {"id": "obs", "text": "avoid pool", "type": "observation",
           "source_fact_ids": ["src", "truncated"]}
    result = store._map_recall_response({"results": [obs, fact], "source_facts": {"src": fact}})
    assert [x.fact_id for x in result] == ["obs", "src"]
    assert result[1].incident_id == "INC-017"


@pytest.mark.parametrize("value", [{}, {"results": None}, {"results": [{"text": "no id"}]},
                                   {"results": [{"text": "bad", "id": "f",
                                     "document_id": "seed:INC-017:postmortem",
                                     "metadata": {"incident_id": "INC-023"}}]}])
def test_invalid_response_cannot_masquerade_as_empty(value):
    with pytest.raises(MemoryUnavailable):
        service()._map_recall_response(value)
