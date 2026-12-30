# Part B · Workflow services

## Purpose

`diagnosis_service.py` loads incidents and selects the memory implementation. `offline_hindsight.py` projects current evidence and runs `hindsight_worker.py` with a 15-second timeout. Keep the worker isolated, credential-free and offline. Only the local fixture matcher supplies offline facts. live_hindsight.py and hindsight_live_worker.py are restricted to a separately approved verification run. The SDK transport replacement depends on the pinned client version. `learning_service.py` saves corrections and resolutions with their destination and exact retry document before retention. `prevention_service.py` stores, approves and evaluates rules.

Preserve the local pending record before retention. Only report retention after a successful call. Keep new proposals inactive until approval. Backtest one candidate without creating evaluation rows. Activation rechecks fixtures and records the reviewer with an atomic status update. The evaluator lives in [prevention](../prevention/agent.md).

## Verification

Use [an isolated database](../../../../docs/PROJECT_GUIDE.md#part-b-tests) for `tests/test_diagnosis.py` and `tests/test_workflow.py`. Check duplicate requests, failed retention, approval and disabling.

## Current checkpoint

Phase 6.3 live comparison passed in all three modes after two retries. The temporary bank was removed. The web app stays local. Wait for Phase 6.4 approval.

`groq_diagnosis.py` selects linked facts and sends current observations to `diagnosis_worker.py` under Part A. The worker receives no bank credentials. The worker journals Groq attempts during comparisons and escapes Unicode for Windows pipes. Keep provider calls out of web startup.

Same-key retries reuse a committed record. Full context uses the four fixed summaries excluding the current incident. The fake projects only retained rows from SQLite and matches related deployments in memory-on mode. Both project directories must be present for the standalone renderer.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
