# Part A - Memory and diagnosis

## Purpose

The [backend](backend/agent.md) owns memory, prompts, rendering, diagnosis and the offline tests. The [evaluation folder](eval/agent.md) records experiments. Use the shared [team agreement](../docs/TEAM_PROMPT.md) and [Part A instructions](../CLAUDE.md). Paths in the team plan are relative to the relevant part.

## Current checkpoint

Phase 2.8. All three INC-101 modes replay offline. The first temporary clone verified nine document hashes. Immediate reuse returned HTTP 400. A second live reset remains unverified. See docs/hindsight-findings.md.

Verify the affected tests, update this guide and related guides, commit and push each checkpoint using the [main procedure](../agent.md#every-checkpoint).
