# Part A · Provider adapters

## Purpose

`hindsight_memory.py` wraps recall, retention, listing and bank reset. `llm_client.py` requests and validates structured Groq responses.

Use replay.py for offline INC-101 recordings. bank_reset.py checks the golden seed IDs before an explicitly confirmed deletion and compares the clone against its source. Live repetition remains unverified.

Preserve document IDs, source IDs, tag scope and failed outcomes. Separate empty recall from provider failure. Verify SDK signatures before changes. Avoid stacking retries or exposing credentials. Bank deletion and bulk calls need explicit authorization.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_hindsight_mapping.py tests/test_llm_client.py tests/test_bakeoff_classification.py`. Use SDK-shaped fakes.

## Current checkpoint

Phase 2.8. All three INC-101 modes replay offline. The first temporary clone verified nine document hashes. Immediate reuse returned HTTP 400. A second live reset remains unverified. See docs/hindsight-findings.md.

A format rejection can change response format on the same model. Use FallbackDiagnosisClient.configured() only for ordinary diagnoses. Its secondary is configurable with LLM_FALLBACK_MODEL.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
