# Part A · Data and provider scripts

## Purpose

These commands generate fixtures, check external access, compare models and manage banks. Read [the effects of each script](../../../docs/PROJECT_GUIDE.md#scripts-and-external-effects) before running it.

`check_keys.py` and `hindsight_smoke.py` can call providers immediately. `live_gate.py` defaults to planning. `seed.py` and `reset_memory.py` default to local reports and require injected clients for live use. A confirmed live reset deletes demo before cloning golden. Run `python -m scripts.reset_check` to preview a disposable verification. Live checks require fresh authorization and an exclusive private journal. A fallback clone does not count as successful ID reuse. Run `python -m scripts.diagnose --mode on` with DEMO_MODE=replay for an offline diagnosis.

## Verification

From `Part-A/backend/`, use `python -B scripts/generate_scale_set.py --check` for a read-only check. Run `python -m pytest -q tests/test_live_gate.py tests/test_seed_reset.py tests/test_memory_smoke.py` without provider keys.

## Current checkpoint

Phase 6.5.1. Delayed ID reuse returned HTTP 400. Two fresh clones matched all nine document hashes. Cleanup was confirmed. Do not run the delete-first demo reset.

Run python -m scripts.evaluate --check for a no-network comparison with the committed report. Omit --check to regenerate the report. offline_baseline.py uses word overlap and fixed signal checks. Preview learning_check.py with python -m scripts.learning_check. Its live run requires separate authorization and a new temporary bank. Use diagnosis_check.py via the diagnosis stage for three comparable modes. --temporary creates, seeds and removes a fresh bank. Use model_comparison.py through live_gate.py for schema checks. Count HTTP attempts and returned responses separately. Both seed paths read the nine reviewed postmortems from app/history.py. Repeated probes reuse the same tags, metadata and IDs.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
