# Part B · Product workspace

## Purpose

This project contains the application an engineer uses to inspect evidence, request a diagnosis, submit a resolution and approve deployment checks.

Scope each change to the [backend](backend/agent.md) or the [frontend](frontend/agent.md). Check the [HTTP contract](../docs/PROJECT_GUIDE.md#http-api) when a change affects both. Start Python in `Part-B/backend/` and npm in `Part-B/frontend/`.

## Verification

Follow the [local development instructions](../docs/PROJECT_GUIDE.md#local-development). Use a disposable database and synthetic fixtures. Keep provider keys out of the browser.

## Current checkpoint

Phase 1.4 verified a separate `.venv` in each backend with Python 3.12.10. Each interpreter imports its own `app`. Both dependency checks passed.

The backend uses fake diagnosis and memory, persistent SQLite records and a deterministic evaluator. The frontend guide covers browser setup, the fixed resolution example and verification of the approval flow.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../agent.md#every-checkpoint).
