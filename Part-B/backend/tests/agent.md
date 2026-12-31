# Part B · API and rule tests

## Purpose

`test_api.py` and `test_diagnosis.py` cover endpoints and fake diagnosis. `test_prevention.py` checks the evaluator. `test_workflow.py` exercises resolution, approvals and deployment decisions.

**Use a disposable database.** Workflow setup calls `POST /api/demo/reset`, which clears all registered tables. Set `DATABASE_URL` to a unique test file before any app import. Keep this suite separate from Part A.

## Verification

Follow the [PowerShell test setup](../../../docs/PROJECT_GUIDE.md#part-b-tests) from the repository root. From `Part-B/backend/`, run `python -m pytest -q tests` only after isolating the database.

## Current checkpoint

Phase 6.4. INC-105 newly identified lock contention and cited the INC-103 correction in one live comparison. Cleanup confirmed. Wait for Phase 6.5 approval.

`test_groq_diagnosis.py` blocks worker networking, substitutes the Groq SDK client and replaces Hindsight transport. It checks mode isolation, evidence, persistence, rejected responses, Unicode round trips and the six-attempt cap including format fallback.

`test_verify_hindsight.py` rehearses bank ownership, journal durability, request limits, duplicate submissions, identical sibling observations, correction citations, source matching and cleanup with simulated transports. Keep live flags out of CI.

test_hindsight_offline.py requires the Part A virtual environment and covers the SDK boundary, saved retries, failure handling and local reset. test_evaluation.py verifies the saved curve, simulated history, diagnosis errors and recovery. test_rule_lifecycle.py checks proposal provenance, preview isolation, stored approvals, rejection, concurrent decisions and disabling. test_learning_scope.py verifies SQLite upgrades, destination isolation and snapshot reuse with mocked retention. test_learning.py checks concurrent submissions, retries, conflicting keys, durable fake recall and preservation of earlier diagnoses. Use this backend's pytest 8.x environment.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
