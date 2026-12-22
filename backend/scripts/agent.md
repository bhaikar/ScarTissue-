# Part A · Data and provider scripts

## Purpose

These commands generate fixtures, check external access, compare models and manage banks. Read [the effects of each script](../../docs/PROJECT_GUIDE.md#scripts-and-external-effects) before running it.

`check_keys.py` and `hindsight_smoke.py` can call providers immediately. `live_gate.py` defaults to planning. `seed.py` and `reset_memory.py` default to local reports and require injected clients for live use. Live reset deletes demo before cloning golden.

## Verification

From `backend/`, use `python -B scripts/generate_scale_set.py --check` for a read-only check. Run `python -m pytest -q tests/test_live_gate.py tests/test_seed_reset.py tests/test_memory_smoke.py` without provider keys.

## Current checkpoint

Phase 1.1 preserved 6 source or data files directly in this folder. The recovery checkpoint leaves implementation behavior unchanged.

The standalone seed includes all 13 cases. The staged seed reserves four cases and retains nine historical incidents before duplicate probes. Reconcile those inputs before evaluating learning.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
