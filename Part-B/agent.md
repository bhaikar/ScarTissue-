# Part B · Product workspace

## Purpose

This project contains the application an engineer uses to inspect evidence, request a diagnosis, submit a resolution and approve deployment checks.

Scope each change to the [backend](backend/agent.md) or the [frontend](frontend/agent.md). Check the [HTTP contract](../docs/PROJECT_GUIDE.md#http-api) when a change affects both. Start Python in `Part-B/backend/` and npm in `Part-B/frontend/`.

## Verification

Follow the [local development instructions](../docs/PROJECT_GUIDE.md#local-development). Use a disposable database and synthetic fixtures. Keep provider keys out of the browser.

## Current checkpoint

Phase 1.5 Local verification passed for 48 Part A tests, 15 Part B tests with isolated SQLite and the frontend production build. Provider integration and browser behavior remain unverified.

The backend uses fake diagnosis and memory, persistent SQLite records and a deterministic evaluator. The frontend guide covers browser setup, the fixed resolution example and verification of the approval flow.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../agent.md#every-checkpoint).
