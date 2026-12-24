# Part B · Application composition

## Purpose

`main.py` registers the routers and CORS. `config.py` reads process settings. `database.py` builds the engine. `contracts.py` defines this application’s data models, requests and service protocols.

Trace [routes](routes/agent.md) into [services](services/agent.md), [models](models/agent.md) and [prevention](prevention/agent.md). Coordinate contract changes with Part A. Keep HTTP details out of the evaluator.

## Verification

Compare registered paths with `/openapi.json` on a running test instance and the [API inventory](../../../docs/PROJECT_GUIDE.md#http-api). Check CORS against the frontend origin.

## Current checkpoint

Phase 3.2. The Part B API retries saved learning records, rejects conflicting keys and uses confirmed lessons on related deployments. All 24 offline API and workflow tests passed.

All six routers use the local package. Setting `DEMO_MODE` alone does not connect the Part A adapters.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
