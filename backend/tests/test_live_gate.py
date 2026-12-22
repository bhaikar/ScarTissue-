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
