# ScarTissue agent handoff

**Resume after the Phase 6.5 disposable reset experiment on `origin/feat/a-contracts`.** Wait for explicit approval before any shared-bank change, new live calls or Phase 7. Check the current branch, status and recent commits before making changes. The last working tree also contained a modified `.claude/settings.json` and untracked `CONTINUE.txt`. Preserve both outside your commits.

**The Phase 6.5 live run has ended. Stay offline until the user approves new live calls.** No Hindsight or Groq requests, credential probes, provider health checks, bank operations or remote resets. Previous bounded approvals were for earlier experiments only. Routine checkpoint pushes to GitHub remain authorized.

## Start here

For running the local application from PowerShell, use the root [run guide](run.md).

1. Read [AGENTS.md](AGENTS.md), [agent.md](agent.md), each affected folder's guide, [CLAUDE.md](CLAUDE.md) and the [team agreement](docs/TEAM_PROMPT.md). The original references are the [build guide](ScarTissue-BUILD-GUIDE.md), [architecture](ScarTissue-ARCHITECTURE.md) and [developer brief](ScarTissue-Developer-Brief.md). Use the [project guide](docs/PROJECT_GUIDE.md) for actual behavior, setup and API paths.
2. Work one part at a time. The user specifically authorized Part B's offline Hindsight integration. Keep shared contracts frozen unless jointly approved. Present the next plan before implementing it.
3. Maintain an `agent.md` in each project-owned folder. Update affected guides in the same checkpoint. Verify, stage by path, inspect the staged diff, run `git diff --cached --check`, commit and push every checkpoint to the working branch. Compare local HEAD with `git ls-remote origin refs/heads/feat/a-contracts`. Check CI and report results. Keep main for reviewed merges.

## What works

- Part A owns the provider adapters, prompts, citations and evaluation. Earlier live INC-101 results are archived. See [provider findings](docs/hindsight-findings.md). The [offline evaluation](Part-A/eval/results/offline_evaluation.json) passed 4/6 scenarios with memory off, 6/6 with memory on and 5/6 with full context. These are simulated results. The displayed learning curve is a saved report independent of the current session.
- Part B provides FastAPI, SQLite, a React workspace, corrections, retained resolutions, retries, rule previews, human approval and deployment evaluation. [Demo recovery](docs/demo-recovery.md) includes the walkthrough and [captioned backup](docs/ScarTissue-Phase5.webm).
- At `45f2a3b`, 107 Part A tests, 83 Part B tests and all four CI jobs passed. A browser rehearsal in offline SDK mode verified the comparison, lock control, retention, reuse and rule enforcement. No new live calls were made.

## How the offline integration works

Both Python packages are named `app`. Keep separate virtual environments and processes. Part B defaults to `DEMO_MODE=fake`. The only other accepted value is `hindsight_offline`. [Service selection](Part-B/backend/app/services/diagnosis_service.py) keeps diagnosis deterministic in both modes. Setting `live` stops startup.

[The bridge](Part-B/backend/app/services/offline_hindsight.py) translates incident data and runs [the worker](Part-B/backend/app/services/hindsight_worker.py) under Part A's interpreter with a 15-second timeout. The worker blocks networking before importing the pinned SDK and [Part A adapter](Part-A/backend/app/integrations/hindsight_memory.py). It substitutes a local memory API. Part B's fixture matcher supplies recall candidates and SQLite persists learning. An acknowledgement proves local request handling only. Memory off and full context bypass the worker. Keep this safe path intact.

For a local check, prepare both environments using the [setup guide](docs/PROJECT_GUIDE.md#offline-hindsight-integration). Run the following from the repository root in a fresh PowerShell terminal without exported provider credentials. **Tests and demo reset clear all tables in the configured database.**

```powershell
Set-Location Part-B/backend
$env:DEMO_MODE = "fake"
$db = Join-Path $env:TEMP "scartissue-$([guid]::NewGuid()).db"
$env:DATABASE_URL = "sqlite:///" + $db.Replace('\', '/')
.\.venv\Scripts\python.exe -m pytest -q tests/test_hindsight_offline.py
.\.venv\Scripts\python.exe -m pytest -q tests
```

**Checkpoint 6.2.1** Part B validates linked evidence and keeps extracted text separate from local diagnosis rules. All 96 backend tests passed offline.

**Checkpoint 6.2.2** The isolated transport is available only to an explicit verification caller. All 109 backend tests passed offline. This checkpoint used simulated transport only.

**Checkpoint 6.2.3** Saved learning is scoped to its provider and bank. Retries reuse the saved document. All 116 Part B tests passed offline. This checkpoint used mocked acknowledgements.

**Checkpoint 6.2.4** The [live verification](docs/hindsight-findings.md#phase-624---part-b-live-verification) matched three source facts after retaining one resolution. Repeating the request reused the original receipt. Cleanup was confirmed within eight Hindsight attempts. No Groq calls were made. All 125 Part B tests passed with three deprecation warnings. Web startup remains offline.

**Checkpoint 6.3 (offline)** Part B's isolated diagnosis app uses Part A's Groq client and diagnosis pipeline. All 134 Part B tests passed with three deprecation warnings. The new tests substitute both providers. The normal app stays offline. See the [verification boundary](docs/PROJECT_GUIDE.md#phase-63).

**Checkpoint 6.3 (live)** The [INC-101 comparison](docs/PROJECT_GUIDE.md#phase-63-live-comparison) passed after two retries. All three modes identified retry amplification. Memory-on cited INC-017 with three linked facts. Five Groq and nine Hindsight attempts included confirmed temporary bank cleanup. All 135 Part B tests passed. The subsequent Phase 6.4 check covers one correction.

**Checkpoint 6.4** The [live learning comparison](docs/PROJECT_GUIDE.md#phase-64) passed. INC-105 moved from a general query slowdown to lock contention with an INC-103 citation. Two Groq and eight Hindsight attempts included confirmed cleanup. All 139 Part B tests passed. The regular web app remains local.

**Checkpoint 6.5.1** The [disposable reset report](docs/reset-verification.json) shows two fresh copies matched nine documents. A deleted ID still returned HTTP 400 after 15 seconds. All temporary banks were removed within 22 Hindsight operations with no Groq use. Shared banks were untouched.

## Proposed next checkpoints

1. **6.5 - Shared reset.** Do not delete demo to reuse its ID. Review how to select a verified fresh copy before changing the fixed bank policy. Keep Part B local reset independent.
2. **Later** — Authorized live evaluation, end-to-end verification, deployment decisions and final submission materials. The earlier 12–20 hour estimate was provisional and depends on provider behavior and hosting scope.
