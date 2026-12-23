# Hindsight verification

## What the offline tests establish

Part A uses hindsight-client 1.2.1. Retention must report success for the intended bank and synchronous completion. The adapter maps the SDK listing's `items` rows and filters by incident ID after pagination. Retrieval uses the organization tag across services. The mapper deduplicates linked sources from the [recall response](https://hindsight.ai/oss/developer/api/recall).

The staged smoke check writes identical content twice under one ID. It counts [documents](https://hindsight.ai/oss/developer/api/documents) independently of extracted facts and requires a linked fact that preserves the failed pool increase. See [retention behavior](https://hindsight.ai/oss/developer/api/retain). Fake SDK responses exercise the checks offline.

## Live evidence

The [Phase 2 smoke report](../Part-A/eval/results/live_gate_smoke.json) records six calls including creation and cleanup of a fresh synthetic bank. Two synchronous writes with the same ID left exactly one document. Recall returned two linked facts, including the failed pool increase. The first retention took 4.99 seconds, the repeated retention 2.73 seconds and recall 0.92 seconds. These are single observations, not latency percentiles. The test did not compare observation scopes or bank missions.

## Live INC-101 comparison

Each run wrote nine reviewed postmortems twice via synchronous batch retention. Listing confirmed nine unique document IDs both times. Each used a fresh temporary bank and verified cleanup. The [initial run](../Part-A/eval/results/phase2_diagnose_413.json) stopped when Groq rejected the memory-on request with HTTP 413. Its first answer remains recorded.

The [second run](../Part-A/eval/results/live_gate_diagnose.json) restricted history to complete, source-linked facts within 4,200 serialized characters. The first batch took 7.04 seconds, the repeat 3.06 seconds and recall 1.87 seconds. The prompt included 26 facts from seven incidents including failed pool increases and the alternative lock-contention case INC-023. The answer cited INC-017, INC-024 and INC-031 for retry amplification and warned against increasing the pool. This single example did not test alternative missions, scope settings or later learning.
