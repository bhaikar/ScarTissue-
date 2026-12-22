import pytest
from scripts.live_gate import DEFAULT_CAPS, plan, validate_delete_bank, validate_stage_bank, SMOKE_BANK

@pytest.mark.parametrize("stage", ["bake_off", "smoke", "seed", "diagnose"])
def test_default_cap_covers_worst_case(stage):
    assert DEFAULT_CAPS[stage] >= plan(stage, DEFAULT_CAPS[stage], 3.0, "scar-tissue-golden")["estimated_worst_case"]

def test_bake_off_plan_numbers():
    result = plan("bake_off", DEFAULT_CAPS["bake_off"], 3.0, "scar-tissue-golden")
    assert result["groq_planned"] == 20
    assert result["groq_worst_case"] == 22
    assert result["call_cap"] == 22
    assert result["estimated_worst_case"] == 22

def test_smoke_rejects_protected_banks():
    with pytest.raises(ValueError): validate_stage_bank("smoke", "scar-tissue-golden")
    with pytest.raises(ValueError): validate_stage_bank("smoke", "scar-tissue-demo")

def test_smoke_accepts_only_throwaway_bank():
    validate_stage_bank("smoke", "scar-tissue-smoke-test")

def test_delete_is_smoke_only():
    validate_delete_bank("smoke", "scar-tissue-smoke-test")
    with pytest.raises(ValueError): validate_delete_bank("smoke", "scar-tissue-demo")
    with pytest.raises(ValueError): validate_delete_bank("seed", "scar-tissue-smoke-test")


def test_smoke_checks_one_document_even_when_it_yields_multiple_facts():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    from scripts.live_gate import SMOKE_DOCUMENT_ID, verify_smoke

    client = Mock()
    client.retain.side_effect = lambda bank, **kw: {"success": True, "bank_id": bank}
    client.documents.list_documents = AsyncMock(return_value=SimpleNamespace(
        total=1, items=[SimpleNamespace(id=SMOKE_DOCUMENT_ID)]
    ))
    client.recall.return_value = {"results": [
        {"document_id": SMOKE_DOCUMENT_ID, "id": "f1", "text": "DB pool increase failed"},
        {"document_id": SMOKE_DOCUMENT_ID, "id": "f2", "text": "Rollback helped"},
    ]}
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        result = verify_smoke(client, lambda f: f())
        assert result["verified"] and result["linked_facts"] == 2
        assert client.retain.call_count == 2
        client.delete_bank.assert_not_called()
        client.documents.list_documents.return_value.total = 2
        second = verify_smoke(client, lambda f: f(), cleanup=True)
        assert not second["verified"] and second["bank"] != result["bank"]
        client.delete_bank.assert_called_once_with(second["bank"])
    finally:
        loop.close()
        asyncio.set_event_loop(None)
