# Part B · API and workflow

## Purpose

This FastAPI service owns HTTP routes, SQLite persistence and deployment checks. `pyproject.toml` declares runtime and test dependencies.

Start in [app](app/agent.md). [Fixtures](fixtures/agent.md) provide source data and [tests](tests/agent.md) cover the local simulation. Set `DATABASE_URL` before importing the app. Keep the root Part A package off this process’s Python path.

## Verification

From `Part-B/backend/`, install `python -m pip install -e ".[test]"` in a dedicated environment. Start `python -m uvicorn app.main:app --reload --port 8000` with a demo database. Check `/api/health`.

## Current checkpoint

Phase 6.4. INC-105 newly identified lock contention and cited the INC-103 correction in one live comparison. Cleanup confirmed. Wait for Phase 6.5 approval.

Preview the standalone verification plan with `python -m verify_hindsight`. Use `--check-correction` for the [INC-105 learning preview](../../docs/PROJECT_GUIDE.md#phase-64). Add `--compare-groq` to preview the three-mode comparison. See the [comparison results](../../docs/PROJECT_GUIDE.md#phase-63-live-comparison). The [live findings](../../docs/hindsight-findings.md) record a single authorized run. Keep journals outside the repository. New live operations require separate approval.

Part B creates SQLModel tables on import and startup. The health check reports API liveness only. The workflow suite clears its configured database. Prepare Part A's .venv for the [offline Hindsight integration](../../docs/PROJECT_GUIDE.md#offline-hindsight-integration) and full backend suite.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
