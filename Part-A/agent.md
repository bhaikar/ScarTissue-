# Part A ? Memory and diagnosis

## Purpose

The [backend](backend/agent.md) owns memory, prompts, rendering, diagnosis and the offline tests. The [evaluation folder](eval/agent.md) records experiments. Use the shared [team agreement](../docs/TEAM_PROMPT.md) and [Part A instructions](../CLAUDE.md). Paths in the team plan are relative to the relevant part.

## Current checkpoint

Phase 1.6 The Part A CI job runs pytest and a scale fixture reproduction check with Python 3.12. Local verification passed all 48 tests. Keep provider secrets out of the environment.

Verify the affected tests, update this guide and related guides, commit and push each checkpoint using the [main procedure](../agent.md#every-checkpoint).
