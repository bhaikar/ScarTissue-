# Part A · Evaluation

## Purpose

This folder collects evidence about provider behavior, diagnosis modes and learning experiments. [Results](results/agent.md) contains the available reports.

Use controlled scenarios and preserve the model, prompt version, history split and number of runs. Record schema validity, citation validity and scenario outcomes separately.

## Verification

Compare each report with its producing script in [backend/scripts](../backend/scripts/agent.md). Check completion, sample count and failure classification before publishing a conclusion.

## Current checkpoint

Phase 2.8. All three INC-101 modes replay offline. The first temporary clone verified nine document hashes. Immediate reuse returned HTTP 400. A second live reset remains unverified. See docs/hindsight-findings.md.

The staged gate produces JSON. A full evaluation runner and learning-curve dataset are pending.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [Part A guide](../agent.md).
