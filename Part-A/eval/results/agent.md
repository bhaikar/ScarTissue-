# Part A · Experiment reports

## Purpose

This folder holds synthetic provider reports. Keep live_gate_diagnose.json stable for replay. phase2_reset.json records the first disposable test with immediate reuse. Future reset_check.py runs use reset_latest.json. Use them to distinguish completed experiments from interrupted attempts.

Check stage, completed stages, call count, timings, errors and model records. Preserve evidence of failures. Never publish credentials or sensitive provider output.

## Verification

From the repository root, use `python -m json.tool Part-A/eval/results/live_gate_bake_off.json` to check the current report format. Verify the meaning of the fields separately.

## Current checkpoint

Phase 5.1. The offline evaluator covers six diagnostic scenarios in three modes plus archived INC-101 replay, a learning curve and prompt size checks. All 107 Part A tests passed.

offline_evaluation.json keeps deterministic simulation outputs separate from three replayed INC-101 captures. Regeneration changes the timestamp and local timings. The original live_gate_bake_off.json file records one call, `ModelOutputInvalid` and no completed stage. It provides no model winner or accuracy estimate.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
