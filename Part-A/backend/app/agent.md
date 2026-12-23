# Part A · Application library

## Purpose

`contracts.py` defines incident, evidence, diagnosis and service interfaces. `fixture_schema.py` defines the stricter historical data models.

Follow [services](services/agent.md) for orchestration, [prompts](prompts/agent.md) for model input, [integrations](integrations/agent.md) for network calls and [rendering](rendering/agent.md) for memory documents. Jointly review shared changes with Part B.

## Verification

From `Part-A/backend/`, run `python -m pytest -q tests/test_contracts.py tests/test_fixtures.py`. Compare both versions of `Incident` and `MemoryMode` when reviewing compatibility.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

Part A uses string logs and metric mappings. Part B uses structured lists. Both declare their own enums, which matters for identity checks.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
