# Part B · Product workspace

## Purpose

This project contains the application an engineer uses to inspect evidence, request a diagnosis, submit a resolution and approve deployment checks.

Scope each change to the [backend](backend/agent.md) or the [frontend](frontend/agent.md). Check the [HTTP contract](../docs/PROJECT_GUIDE.md#http-api) when a change affects both. Start Python in `Part-B/backend/` and npm in `Part-B/frontend/`.

## Verification

Follow the [local development instructions](../docs/PROJECT_GUIDE.md#local-development). Use a disposable database and synthetic fixtures. Keep provider keys out of the browser.

## Current checkpoint

Phase 5.3. The workspace compares diagnoses, shows the saved offline curve and confirms demo resets. TypeScript, production build and Chromium checks passed from 320 to 1440 pixels.

The backend demonstrates learning through SQLite-backed simulated memory. It loads the pure Part A renderer without importing the other app package. The frontend guide covers browser setup, the editable correction and resolution forms, saved-record retry and the Deployment checks dialog for backtesting and rule review.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../agent.md#every-checkpoint).
