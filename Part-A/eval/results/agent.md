# Part A · Experiment reports

## Purpose

This folder holds JSON reports from `Part-A/backend/scripts/live_gate.py`. Use them to distinguish completed experiments from interrupted attempts.

Check stage, completed stages, call count, timings, errors and model records. Preserve evidence of failures. Never publish credentials or sensitive provider output.

## Verification

From the repository root, use `python -m json.tool Part-A/eval/results/live_gate_bake_off.json` to check the current report format. Verify the meaning of the fields separately.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

The original live_gate_bake_off.json file records one call, `ModelOutputInvalid` and no completed stage. It provides no model winner or accuracy estimate.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
