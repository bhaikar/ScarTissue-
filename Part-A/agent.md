# Part A ? Memory and diagnosis

## Purpose

The [backend](backend/agent.md) owns memory, prompts, rendering, diagnosis and the offline tests. The [evaluation folder](eval/agent.md) records experiments. Use the shared [team agreement](../docs/TEAM_PROMPT.md) and [Part A instructions](../CLAUDE.md). Paths in the team plan are relative to the relevant part.

## Current checkpoint

Phase 1.4 verified a separate `.venv` in each backend with Python 3.12.10. Each interpreter imports its own `app`. Both dependency checks passed.

Verify the affected tests, update this guide and related guides, commit and push each checkpoint using the [main procedure](../agent.md#every-checkpoint).
