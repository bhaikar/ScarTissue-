# Part B · Workflow services

## Purpose

`diagnosis_service.py` loads incidents and constructs fake providers. `learning_service.py` saves corrections and resolutions. `prevention_service.py` stores, approves and evaluates rules.

Preserve the local pending record before retention. Only report retention after a successful call. Keep new proposals inactive until approval. The evaluator lives in [prevention](../prevention/agent.md).

## Verification

Use [an isolated database](../../../../docs/PROJECT_GUIDE.md#part-b-tests) for `tests/test_diagnosis.py` and `tests/test_workflow.py`. Check duplicate requests, failed retention, approval and disabling.

## Current checkpoint

Phase 1.2 reconciled this directory with the authored files on `origin/main`. Keep Part B independent of the Part A Python path.

Returning an existing key prevents a second insert but does not retry a failed write. Fake recall uses fixed evidence positions. A retained item can appear in a listing without influencing diagnosis.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
