# Part A · Provider adapters

## Purpose

`hindsight_memory.py` wraps recall, retention, listing and bank reset. `llm_client.py` requests and validates structured Groq responses.

Preserve document IDs, source IDs, tag scope and failed outcomes. Separate empty recall from provider failure. Verify SDK signatures before changes. Avoid stacking retries or exposing credentials. Bank deletion and bulk calls need explicit authorization.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_hindsight_mapping.py tests/test_llm_client.py tests/test_bakeoff_classification.py`. Use SDK-shaped fakes.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

A format rejection can change response format on the same model. Use FallbackDiagnosisClient.configured() only for ordinary diagnoses. Its secondary is configurable with LLM_FALLBACK_MODEL.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
