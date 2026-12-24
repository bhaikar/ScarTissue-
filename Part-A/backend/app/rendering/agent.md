# Part A · Memory documents

## Purpose

`renderers.py` produces deterministic text for historical postmortems, corrections and verified resolutions.

Keep failed and successful actions distinct and preserve verification evidence, applicability and contradictions. learning.py uses the persisted record ID to produce stable document IDs. Correction confidence and supersession belong to the correction, never a remediation outcome. Coordinate changes to renderer inputs with Part B.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_render.py tests/test_seed_reset.py`. Check the failed pool increase and successful rollback in `INC-017`.

## Current checkpoint

Phase 3.1. INC-103 corrections and verified outcomes use separate stable IDs. The INC-105 sibling comparison passed with test doubles. Live evidence remains unverified after an interrupted run. Temporary cleanup succeeded.

The postmortem renderer groups `FAILED` and `SUCCEEDED` attempts. Runbook outcomes are separate. Part B currently sends JSON directly.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
