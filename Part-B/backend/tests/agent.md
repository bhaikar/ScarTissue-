# Part B · API and rule tests

## Purpose

`test_api.py` and `test_diagnosis.py` cover endpoints and fake diagnosis. `test_prevention.py` checks the evaluator. `test_workflow.py` exercises resolution, approvals and deployment decisions.

**Use a disposable database.** Workflow setup calls `POST /api/demo/reset`, which clears all registered tables. Set `DATABASE_URL` to a unique test file before any app import. Keep this suite separate from Part A.

## Verification

Follow the [PowerShell test setup](../../../docs/PROJECT_GUIDE.md#part-b-tests) from the repository root. From `Part-B/backend/`, run `python -m pytest -q tests` only after isolating the database.

## Current checkpoint

Phase 1.5 All 15 backend tests passed with a disposable SQLite database. Three deprecation warnings concern the Starlette test client and FastAPI startup events.

This suite uses in-process clients and fake memory. It cannot demonstrate durable Hindsight learning. Use this backend?s own pytest 8.x environment.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
