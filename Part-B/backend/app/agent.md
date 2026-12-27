# Part B · Application composition

## Purpose

`main.py` registers the routers and CORS. `config.py` reads process settings. `database.py` builds the engine. `contracts.py` defines this application’s data models, requests and service protocols.

Trace [routes](routes/agent.md) into [services](services/agent.md), [models](models/agent.md) and [prevention](prevention/agent.md). Coordinate contract changes with Part A. Keep HTTP details out of the evaluator.

## Verification

Compare registered paths with `/openapi.json` on a running test instance and the [API inventory](../../../docs/PROJECT_GUIDE.md#http-api). Check CORS against the frontend origin.

## Current checkpoint

Phase 6.2.1. Part B validates linked evidence and keeps extracted text separate from local diagnosis rules. All 96 backend tests passed offline.

All seven routers use the local package. DEMO_MODE defaults to fake. The hindsight_offline option loads Part A's memory adapter only in a network-blocked worker. Other values stop startup.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
