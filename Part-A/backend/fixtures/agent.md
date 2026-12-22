# Part A · Incident data

## Purpose

`incidents.json` holds 13 synthetic cases, `runbooks.json` holds five runbooks and `incidents_scale.json` holds 100 generated cases.

Preserve `INC-017` and `INC-024` as retry precedents, `INC-023` and `INC-029` as controls, and `INC-101` through `INC-104` as held-out cases. Change the generator when adjusting generated data.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_fixtures.py` and `python -B scripts/generate_scale_set.py --check`. Check ISO timestamps separately.

## Current checkpoint

Phase 2.1. Corrected the 72 invalid scale dates without changing IDs or scenario content. The generator and regression test cover all 100 records.

The calendar check parses both timestamps for every row and verifies daily spacing and one-hour durations.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
