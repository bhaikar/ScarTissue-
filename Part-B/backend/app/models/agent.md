# Part B · Stored records

## Purpose

`database.py` defines SQLModel records for diagnoses, learning, rules, deployment evaluations and audits. `api.py` re-exports the Part B contracts.

Preserve diagnosis snapshots, document IDs and unique idempotency keys. Keep rule status and approval identity consistent between JSON and columns. Check existing database compatibility before changing a table.

## Verification

Use the [isolated test setup](../../../../docs/PROJECT_GUIDE.md#part-b-tests) and inspect round trips for saved diagnoses, duplicate submissions and rule status. Verify changes on a disposable database.

## Current checkpoint

Phase 1.2 reconciled this directory with the authored files on `origin/main`. Keep Part B independent of the Part A Python path.

Incidents and their display status come from JSON. The audit table exists but routes do not populate it. `create_all` does not provide a migration history.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
