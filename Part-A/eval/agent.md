# Part A · Evaluation

## Purpose

This folder collects evidence about provider behavior, diagnosis modes and learning experiments. [Results](results/agent.md) contains the available reports.

Use controlled scenarios and preserve the model, prompt version, history split and number of runs. Record schema validity, citation validity and scenario outcomes separately.

## Verification

Compare each report with its producing script in [backend/scripts](../backend/scripts/agent.md). Check completion, sample count and failure classification before publishing a conclusion.

## Current checkpoint

Phase 5.1. The offline evaluator covers six diagnostic scenarios in three modes plus archived INC-101 replay, a learning curve and prompt size checks. All 107 Part A tests passed.

scripts/evaluate.py produces offline_evaluation.json. The approved local curve has a source and a points array with incidents_learned, scenarios_passed and scenarios_tested. The simulation cannot establish provider quality.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [Part A guide](../agent.md).
