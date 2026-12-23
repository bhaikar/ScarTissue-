# Part A · Diagnosis orchestration

## Purpose

`diagnosis_service.py` assembles prompts and results. `memory_service.py` bounds recall queries. `diagnosis_logic.py` checks citations and confidence. `fakes.py` supplies test doubles.

Trace `assemble()` before `diagnose()`. Keep `off`, `on` and `full_context` distinct. Validate supporting IDs against evidence and surface `validation_failed`. Maintain the 1,200-character query budget.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_diagnosis_service.py tests/test_diagnosis_logic.py tests/test_query_builder.py`. Check missing memory and unknown citations.

## Current checkpoint

Phase 2.7. INC-101 passed citation checks in all three live modes. Memory supplied 26 facts from seven sources. The repeated seed left nine documents. Both temporary diagnosis banks were removed.

Full context uses reviewed historical documents only and excludes the current incident. The memory-on prompt includes only whole linked facts that fit its 4,200-character history budget. Only recall fills the result’s fact IDs. The offline fake does not learn from retained entries.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
