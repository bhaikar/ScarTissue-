# Part B · HTTP endpoints

## Purpose

The six routers serve incidents, diagnoses, corrections and resolutions, memory, preventive rules, deployment checks and demo reset. The health endpoint is in `main.py`.

Check request and response shapes against `contracts.py`, frontend callers and the [route reference](../../../../docs/PROJECT_GUIDE.md#http-api). Preserve validation, provenance and failure details. Never run demo reset on a shared database.

## Verification

Use the [isolated test setup](../../../../docs/PROJECT_GUIDE.md#part-b-tests) before running `tests/test_api.py` and `tests/test_workflow.py`. Cover missing IDs, invalid transitions and retryable failures.

## Current checkpoint

Phase 4.1. The API validates proposals, previews all three fixtures and enforces only explicitly approved rules. The 60 backend tests passed with isolated SQLite.

Retry saved learning with POST /api/incidents/{incident_id}/learning-records/{record_id}/retry. Conflicting submissions return 409. Use GET /api/preventive-rules and GET /api/deployments for review. Backtest is isolated. Only approval activates a proposal, and direct submissions must start proposed.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
