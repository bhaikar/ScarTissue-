# Hindsight verification

## What the offline tests establish

Part A uses hindsight-client 1.2.1. Retention must report success for the intended bank and synchronous completion. The adapter maps the SDK listing's `items` rows and filters by incident ID after pagination. Retrieval uses the organization tag across services. The mapper deduplicates linked sources from the [recall response](https://hindsight.ai/oss/developer/api/recall).

The staged smoke check writes identical content twice under one ID. It counts [documents](https://hindsight.ai/oss/developer/api/documents) independently of extracted facts and requires a linked fact that preserves the failed pool increase. See [retention behavior](https://hindsight.ai/oss/developer/api/retain). Fake SDK responses exercise the checks offline.

## Live evidence

The [Phase 2 smoke report](../Part-A/eval/results/live_gate_smoke.json) records six calls including creation and cleanup of a fresh synthetic bank. Two synchronous writes with the same ID left exactly one document. Recall returned two linked facts, including the failed pool increase. The first retention took 4.99 seconds, the repeated retention 2.73 seconds and recall 0.92 seconds. These are single observations, not latency percentiles. The test did not compare observation scopes or bank missions.
