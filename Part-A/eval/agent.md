# Part A · Evaluation

## Purpose

This folder collects evidence about provider behavior, diagnosis modes and learning experiments. [Results](results/agent.md) contains the available reports.

Use controlled scenarios and preserve the model, prompt version, history split and number of runs. Record schema validity, citation validity and scenario outcomes separately.

## Verification

Compare each report with its producing script in [backend/scripts](../backend/scripts/agent.md). Check completion, sample count and failure classification before publishing a conclusion.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

The staged gate produces JSON. A full evaluation runner and learning-curve dataset are pending.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [Part A guide](../agent.md).
