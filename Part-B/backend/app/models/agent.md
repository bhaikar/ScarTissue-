# Part B · Stored records

## Purpose

`database.py` defines SQLModel records for diagnoses, learning, rules, deployment evaluations and audits. `api.py` re-exports the Part B contracts.

Preserve diagnosis snapshots, document IDs and unique idempotency keys. Keep rule status and approval identity consistent between JSON and columns. Check existing database compatibility before changing a table.

## Verification

Use the [isolated test setup](../../../../docs/PROJECT_GUIDE.md#part-b-tests) and inspect round trips for saved diagnoses, duplicate submissions and rule status. Verify changes on a disposable database.

## Current checkpoint

Phase 4.1. The API validates proposals, previews all three fixtures and enforces only explicitly approved rules. The 60 backend tests passed with isolated SQLite.

Incidents and their display status come from JSON. Rule proposals, approval backtests and transitions add audit rows in the same transaction as the rule change. `create_all` does not provide a migration history.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
