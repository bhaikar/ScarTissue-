# Part B · HTTP endpoints

## Purpose

The seven routers serve the saved evaluation curve, incidents, diagnoses, corrections and resolutions, memory, preventive rules, deployment checks and demo reset. The health endpoint is in `main.py`.

Check request and response shapes against `contracts.py`, frontend callers and the [route reference](../../../../docs/PROJECT_GUIDE.md#http-api). Preserve validation, provenance and failure details. Never run demo reset on a shared database.

## Verification

Use the [isolated test setup](../../../../docs/PROJECT_GUIDE.md#part-b-tests) before running `tests/test_api.py` and `tests/test_workflow.py`. Cover missing IDs, invalid transitions and retryable failures.

## Current checkpoint

Phase 6.3. The isolated diagnosis app passed offline tests in all three modes. The normal web app remains local. Obtain separate approval before live verification.

Use `create_verification_app` in diagnosis.py only in a dedicated test process with disposable SQLite. Its dependency override is local to that app. Memory listing and diagnosis return a retryable 503 when the offline worker fails. Reset checks the selected service before clearing local rows and refuses the verification transport. Retry saved learning with POST /api/incidents/{incident_id}/learning-records/{record_id}/retry. Conflicting submissions and retries across destinations return 409. Filter the timeline by provider and bank. Use GET /api/preventive-rules and GET /api/deployments for review. Backtest is isolated. Only approval activates a proposal, and direct submissions must start proposed.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
