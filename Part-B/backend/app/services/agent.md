# Part B · Workflow services

## Purpose

`diagnosis_service.py` loads incidents and constructs fake providers. `learning_service.py` saves corrections and resolutions. `prevention_service.py` stores, approves and evaluates rules.

Preserve the local pending record before retention. Only report retention after a successful call. Keep new proposals inactive until approval. Backtest one candidate without creating evaluation rows. Activation rechecks fixtures and records the reviewer with an atomic status update. The evaluator lives in [prevention](../prevention/agent.md).

## Verification

Use [an isolated database](../../../../docs/PROJECT_GUIDE.md#part-b-tests) for `tests/test_diagnosis.py` and `tests/test_workflow.py`. Check duplicate requests, failed retention, approval and disabling.

## Current checkpoint

Phase 5.2. The read-only offline curve, simulated full history, diagnosis validation and recovery passed 72 backend tests on disposable SQLite.

Same-key retries reuse a committed record. Full context uses the four fixed summaries excluding the current incident. The fake projects only retained rows from SQLite and matches related deployments in memory-on mode. Both project directories must be present for the standalone renderer.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
