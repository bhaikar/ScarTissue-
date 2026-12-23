# Part A · Memory and diagnosis

## Purpose

This Python library turns synthetic incidents and optional Hindsight facts into structured diagnoses. The HTTP server lives in Part B.

Start in [app](app/agent.md) for interfaces and diagnosis. Use [fixtures](fixtures/agent.md) for data, [scripts](scripts/agent.md) for provider experiments and [tests](tests/agent.md) for offline checks. Review [the data boundary](../../docs/PROJECT_GUIDE.md#fixtures-and-contracts) before changing shared shapes.

## Verification

From `Part-A/backend/` in its own environment, install `requirements.txt` and run `python -m pytest -q tests` with provider keys absent. Both Python packages are named `app`. Run them in separate processes.

## Current checkpoint

Phase 2.6. The comparison returned 12/20 usable GPT-OSS answers and 9/20 Qwen answers. All 21 responses passed schema validation. The other 19 attempts were rate-limited. See the project guide for the fallback override.

The library has its own contracts, provider clients and offline fakes. The Part B API constructs independent implementations.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../agent.md#every-checkpoint) and the [Part A guide](../agent.md).
