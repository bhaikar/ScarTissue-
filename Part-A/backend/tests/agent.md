# Part A · Offline tests

## Purpose

The suite covers contracts, fixtures, rendering, prompts, recall, model parsing, diagnosis rules, script plans and fake bank operations.

Keep tests deterministic. Use fake clients, dummy credentials in fixtures and temporary output paths. `conftest.py` refuses exported provider keys and permits loopback sockets only.

## Verification

Run `python -m pytest -q tests` from `Part-A/backend/` with the dependencies in `requirements.txt`. Report actual results separately from live experiments.

## Current checkpoint

Phase 1.2 moved this folder to `Part-A/backend/tests/`. The Part A code and test inputs are unchanged.

The suite includes simulated billing and network failures. The reviewed local environment lacked `pyvenv.cfg`, so no suite result is claimed here.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
