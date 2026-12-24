# Part B · HTTP endpoints

## Purpose

The six routers serve incidents, diagnoses, corrections and resolutions, memory, preventive rules, deployment checks and demo reset. The health endpoint is in `main.py`.

Check request and response shapes against `contracts.py`, frontend callers and the [route reference](../../../../docs/PROJECT_GUIDE.md#http-api). Preserve validation, provenance and failure details. Never run demo reset on a shared database.

## Verification

Use the [isolated test setup](../../../../docs/PROJECT_GUIDE.md#part-b-tests) before running `tests/test_api.py` and `tests/test_workflow.py`. Cover missing IDs, invalid transitions and retryable failures.

## Current checkpoint

Phase 3.2. The Part B API retries saved learning records, rejects conflicting keys and uses confirmed lessons on related deployments. All 24 offline API and workflow tests passed.

Retry saved learning with POST /api/incidents/{incident_id}/learning-records/{record_id}/retry. Conflicting submissions return 409. Backtest returns a placeholder. The direct proposal path accepts the rule status supplied by the caller, so approval enforcement is incomplete.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
