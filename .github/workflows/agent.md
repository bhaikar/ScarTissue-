# Continuous integration

## Purpose

[ci.yml](ci.yml) defines four independent jobs for folder-guide coverage, Part A offline tests and fixture reproduction, Part B tests on disposable SQLite, and a production frontend build. Each backend uses its own virtual environment. The Part B job prepares both so the offline worker runs the pinned SDK in a separate process.

## Verification

Review YAML, action revisions and working directories. Keep checkout credentials disabled after checkout. Never give a test job live provider keys or an existing database. Confirm the run belongs to the pushed SHA and inspect every job result.

## Current checkpoint

Phase 6.1. Part B can run the Hindsight adapter and SDK with a local transport. All 83 backend tests and an offline browser rehearsal passed. Live use remains disabled.

Follow the [parent guide](../agent.md) and [main procedure](../../agent.md#every-checkpoint). Update affected guides, commit, push and verify each checkpoint.
