# Part A - Memory and diagnosis

## Purpose

The [backend](backend/agent.md) owns memory, prompts, rendering, diagnosis and the offline tests. The [evaluation folder](eval/agent.md) records experiments. Use the shared [team agreement](../docs/TEAM_PROMPT.md) and [Part A instructions](../CLAUDE.md). Paths in the team plan are relative to the relevant part.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

Verify the affected tests, update this guide and related guides, commit and push each checkpoint using the [main procedure](../agent.md#every-checkpoint).
