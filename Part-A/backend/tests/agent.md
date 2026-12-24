# Part A · Offline tests

## Purpose

The suite covers contracts, fixtures, rendering, prompts, recall, model parsing, diagnosis rules, script plans and fake bank operations.

Keep tests deterministic. Use fake clients, dummy credentials in fixtures and temporary output paths. `conftest.py` refuses exported provider keys and permits loopback sockets only.

## Verification

Run `python -m pytest -q tests` from `Part-A/backend/` with the dependencies in `requirements.txt`. Report actual results separately from live experiments.

## Current checkpoint

Phase 5.1. The offline evaluator covers six diagnostic scenarios in three modes plus archived INC-101 replay, a learning curve and prompt size checks. All 107 Part A tests passed.

test_evaluate.py rebuilds offline outcomes, checks injection isolation and simulates malformed output and outages. test_replay.py checks all three recorded modes. test_seed_reset.py checks the source manifest, delayed clone, failures and cleanup using test doubles. The suite includes simulated billing and network failures. A fresh virtual environment lives under `Part-A/backend/.venv/`.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
