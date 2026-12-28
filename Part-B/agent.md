# Part B · Product workspace

## Purpose

This project contains the application an engineer uses to inspect evidence, request a diagnosis, submit a resolution and approve deployment checks.

Scope each change to the [backend](backend/agent.md) or the [frontend](frontend/agent.md). Check the [HTTP contract](../docs/PROJECT_GUIDE.md#http-api) when a change affects both. Start Python in `Part-B/backend/` and npm in `Part-B/frontend/`.

## Verification

Follow the [local development instructions](../docs/PROJECT_GUIDE.md#local-development). Use a disposable database and synthetic fixtures. Keep provider keys out of the browser.

## Current checkpoint

Phase 6.2.4. Live verification matched all three INC-017 facts on INC-101 recall. Eight Hindsight attempts included confirmed cleanup. All 125 Part B tests passed offline. Wait for Phase 6.3 approval.

The backend demonstrates learning through SQLite-backed simulated memory. The optional hindsight_offline mode uses Part A's SDK in a separate process with a synthetic transport. It loads the pure Part A renderer without importing the other app package. The frontend guide covers browser setup, the editable correction and resolution forms, saved-record retry and the Deployment checks dialog for backtesting and rule review.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../agent.md#every-checkpoint).
