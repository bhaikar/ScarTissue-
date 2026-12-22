# Continuous integration

## Purpose

[ci.yml](ci.yml) defines four independent jobs for folder-guide coverage, Part A offline tests and fixture reproduction, Part B tests on disposable SQLite, and a production frontend build. Each Python job runs in its own backend directory and virtual environment.

## Verification

Review YAML, action revisions and working directories. Keep checkout credentials disabled after checkout. Never give a test job live provider keys or an existing database. Confirm the run belongs to the pushed SHA and inspect every job result.

## Current checkpoint

Phase 1.6 uses Python 3.12 and Node 24 on Ubuntu. A passing run establishes the offline baseline. Provider behavior and UI interactions need separate verification.

Follow the [parent guide](../agent.md) and [main procedure](../../agent.md#every-checkpoint). Update affected guides, commit, push and verify each checkpoint.
