# Part A · Provider adapters

## Purpose

`hindsight_memory.py` wraps recall, retention, listing and bank reset. `llm_client.py` requests and validates structured Groq responses.

Preserve document IDs, source IDs, tag scope and failed outcomes. Separate empty recall from provider failure. Verify SDK signatures before changes. Avoid stacking retries or exposing credentials. Bank deletion and bulk calls need explicit authorization.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_hindsight_mapping.py tests/test_llm_client.py tests/test_bakeoff_classification.py`. Use SDK-shaped fakes.

## Current checkpoint

Phase 2.4. Hindsight checks now distinguish empty recall, unconfirmed writes and duplicate documents. See docs/hindsight-findings.md for the extent of verification.

Groq fallback changes the response format on the same model. The Hindsight mapper accepts several response shapes. Live source lineage and filtering need confirmation.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
