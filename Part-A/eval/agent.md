# Part A · Evaluation

## Purpose

This folder collects evidence about provider behavior, diagnosis modes and learning experiments. [Results](results/agent.md) contains the available reports.

Use controlled scenarios and preserve the model, prompt version, history split and number of runs. Record schema validity, citation validity and scenario outcomes separately.

## Verification

Compare each report with its producing script in [backend/scripts](../backend/scripts/agent.md). Check completion, sample count and failure classification before publishing a conclusion.

## Current checkpoint

Phase 2.7. INC-101 passed citation checks in all three live modes. Memory supplied 26 facts from seven sources. The repeated seed left nine documents. Both temporary diagnosis banks were removed.

The staged gate produces JSON. A full evaluation runner and learning-curve dataset are pending.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [Part A guide](../agent.md).
