# Part B · API and rule tests

## Purpose

`test_api.py` and `test_diagnosis.py` cover endpoints and fake diagnosis. `test_prevention.py` checks the evaluator. `test_workflow.py` exercises resolution, approvals and deployment decisions.

**Use a disposable database.** Workflow setup calls `POST /api/demo/reset`, which clears all registered tables. Set `DATABASE_URL` to a unique test file before any app import. Keep this suite separate from Part A.

## Verification

Follow the [PowerShell test setup](../../../docs/PROJECT_GUIDE.md#part-b-tests) from the repository root. From `Part-B/backend/`, run `python -m pytest -q tests` only after isolating the database.

## Current checkpoint

Phase 6.1. Part B can run the Hindsight adapter and SDK with a local transport. All 83 backend tests and an offline browser rehearsal passed. Live use remains disabled.

test_hindsight_offline.py requires the Part A virtual environment and covers the SDK boundary, saved retries, failure handling and local reset. test_evaluation.py verifies the saved curve, simulated history, diagnosis errors and recovery. test_rule_lifecycle.py checks proposal provenance, preview isolation, stored approvals, rejection, concurrent decisions and disabling. test_learning.py checks concurrent submissions, retries, conflicting keys, durable fake recall and preservation of earlier diagnoses. Use this backend's pytest 8.x environment.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
