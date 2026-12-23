# Part A · Offline tests

## Purpose

The suite covers contracts, fixtures, rendering, prompts, recall, model parsing, diagnosis rules, script plans and fake bank operations.

Keep tests deterministic. Use fake clients, dummy credentials in fixtures and temporary output paths. `conftest.py` refuses exported provider keys and permits loopback sockets only.

## Verification

Run `python -m pytest -q tests` from `Part-A/backend/` with the dependencies in `requirements.txt`. Report actual results separately from live experiments.

## Current checkpoint

Phase 2.8. All three INC-101 modes replay offline. The first temporary clone verified nine document hashes. Immediate reuse returned HTTP 400. A second live reset remains unverified. See docs/hindsight-findings.md.

test_replay.py checks all three recorded modes. test_seed_reset.py checks the source manifest, delayed clone, failures and cleanup using test doubles. The suite includes simulated billing and network failures. A fresh virtual environment lives under `Part-A/backend/.venv/`.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
