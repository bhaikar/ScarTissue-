# Hindsight verification

## What the offline tests establish

Part A uses hindsight-client 1.2.1. Retention must report success for the intended bank and synchronous completion. The adapter maps the SDK listing's `items` rows and filters by incident ID after pagination. Retrieval uses the organization tag across services. The mapper deduplicates linked sources from the [recall response](https://hindsight.ai/oss/developer/api/recall).

The staged smoke check writes identical content twice under one ID. It counts [documents](https://hindsight.ai/oss/developer/api/documents) independently of extracted facts and requires a linked fact that preserves the failed pool increase. See [retention behavior](https://hindsight.ai/oss/developer/api/retain). Fake SDK responses exercise the checks offline.

## Live evidence

The [Phase 2 smoke report](../Part-A/eval/results/live_gate_smoke.json) records six calls including creation and cleanup of a fresh synthetic bank. Two synchronous writes with the same ID left exactly one document. Recall returned two linked facts, including the failed pool increase. The first retention took 4.99 seconds, the repeated retention 2.73 seconds and recall 0.92 seconds. These are single observations, not latency percentiles. The test did not compare observation scopes or bank missions.

## Live INC-101 comparison

Each run wrote nine reviewed postmortems twice via synchronous batch retention. Listing confirmed nine unique document IDs both times. Each used a fresh temporary bank and verified cleanup. The [initial run](../Part-A/eval/results/phase2_diagnose_413.json) stopped when Groq rejected the memory-on request with HTTP 413. Its first answer remains recorded.

The [second run](../Part-A/eval/results/live_gate_diagnose.json) restricted history to complete, source-linked facts within 4,200 serialized characters. The first batch took 7.04 seconds, the repeat 3.06 seconds and recall 1.87 seconds. The prompt included 26 facts from seven incidents including failed pool increases and the alternative lock-contention case INC-023. The answer cited INC-017, INC-024 and INC-031 for retry amplification and warned against increasing the pool. This single example did not test alternative missions, scope settings or later learning.

## Disposable reset

The [reset report](../Part-A/eval/results/phase2_reset.json) records 11 Hindsight operations. The first [asynchronous clone](https://docs.hindsight.ai/api-reference/clone-bank/) completed and verified nine document IDs and content hashes in 7.5 seconds including polling. Adding a marker raised the count to ten. After deleting the copy, immediate reuse of its ID returned HTTP 400. The cause was not established. Cleanup finished for both temporary banks. Neither shared bank was targeted.

The [reset helper](../Part-A/backend/app/integrations/bank_reset.py) requires the exact golden and demo IDs, explicit confirmation, all nine seed IDs and nonempty hashes before [deleting demo](https://docs.hindsight.ai/api-reference/delete-bank/). It waits 15 seconds after a confirmed deletion, submits the clone, polls the source operation and compares the target manifest. The delay is an unverified precaution. The sequence is non-atomic. A failed clone can leave demo absent. Check the operation and target before attempting recovery. Never delete golden.

For a new disposable verification, preview `python -m scripts.reset_check` from Part A. The live flags `--live --yes-delete-temporary` require fresh budget and cleanup authorization. The [script](../Part-A/backend/scripts/reset_check.py) allows up to 16 operations, creates unique names, checks a test marker and verifies the original nine hashes after each clone. Until two live clones pass, use offline replay for repeatable demonstrations.

## Phase 3 learning check

The live INC-105 experiment was interrupted before its report was saved. A [bank listing](https://docs.hindsight.ai/api-reference/list-banks/) filtered by the unique temporary prefix identified a single bank created during the test. Its deletion returned success. The exact request count and the live effect on diagnosis remain unknown. No replacement run was made.

## Phase 6.2.4 - Part B live verification

The [redacted journal](hindsight-verification.json) records one synthetic run of the [standalone verifier](../Part-B/backend/verify_hindsight.py) with isolated SQLite. Eight Hindsight attempts used the approved allowance of ten. There were no Groq calls. Billing was not measured.

| Check | Observed result | Elapsed |
|---|---|---:|
| Search for the generated bank ID | No matches | 1.015 s |
| Create temporary bank | ID and unique name matched | 1.000 s |
| Recall for INC-101 | Empty | 4.187 s |
| Save INC-017 resolution | Synchronous retention acknowledged | 8.578 s |
| Repeat submission in a new SQLite session | One row, same document ID, zero further writes | Local only |
| List INC-017 facts | 3 linked facts | 7.766 s |
| Recall for INC-101 again | All 3 fact IDs matched the list and the retained document | 5.266 s |
| Delete temporary bank | Success acknowledged | 2.328 s |
| Search for the same bank ID | No matches | 0.359 s |

Times include local process overhead. This check establishes provenance for one resolution in a new bank. It does not measure retrieval quality among competing documents, the correctness of the resolution, or a change in model diagnosis. The app's web modes remain local.

The verifier checks for a collision before [creating a bank](https://docs.hindsight.ai/api-reference/create-or-update-bank/). It reserves three attempts for uncertain creation, [deletion](https://docs.hindsight.ai/api-reference/delete-bank/) and a final [absence check](https://docs.hindsight.ai/api-reference/list-banks/). If interrupted, consult the original local journal for the generated ID, unique name and last started attempt. Count unfinished attempts against the cap. Never rerun blindly or delete an unconfirmed bank. Any subsequent live run or recovery needs fresh authorization.
