# Part A · Incident data

## Purpose

`incidents.json` holds 13 synthetic cases, `runbooks.json` holds five runbooks and `incidents_scale.json` holds 100 generated cases.

Preserve `INC-017` and `INC-024` as retry precedents, `INC-023` and `INC-029` as controls, and `INC-101` through `INC-104` as held-out cases. Change the generator when adjusting generated data.

## Verification

From `backend/`, run `python -m pytest -q tests/test_fixtures.py` and `python -B scripts/generate_scale_set.py --check`. Check ISO timestamps separately.

## Current checkpoint

Phase 1.1 preserved 3 source or data files directly in this folder. The recovery checkpoint leaves implementation behavior unchanged.

The generator reproduces the fixture, but 72 scale cases starting with `INC-228` have invalid dates. String validation does not catch them.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
