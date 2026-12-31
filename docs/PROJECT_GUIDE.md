# ScarTissue project and codebase guide

For PowerShell setup and local startup, see the repository-root [run guide](../run.md).

For the Phase 6.5 reset findings, resumption instructions and approval boundaries, see the [agent handoff](../handoff.md).

Before starting work, follow the [main guide](../agent.md) and the `agent.md` files along the affected path. Work on one part at a time. Update affected guides, commit and push every checkpoint, then confirm the remote commit. Both parts now live in the working branch. Shared guidance stays at the root.

## Purpose

This folder brings together two parts of a hackathon project for engineers responding to production incidents. **Part A** in [`Part-A/backend/`](../Part-A/backend/) builds diagnoses from current evidence and historical memory. **Part B** in [`Part-B/`](../Part-B/) contains the web application, local workflow records and deployment checks. The goal is to help an engineer decide which prior fix applies, recognize one that failed, record what actually worked and turn the lesson into a check for future deployments.

**The two parts run separately in this checkout.** Part B defaults to simulated memory and diagnosis. Its [offline Hindsight mode](#offline-hindsight-integration) also runs Part A's adapter in an isolated worker. It does exercise SQLite persistence and the rule evaluator. It cannot demonstrate that Hindsight learned a correction or that Groq improved a later diagnosis. Part A has both provider adapters and no HTTP server.

The 23 December 2026 review began on `feat/a-contracts` from `2defa78`. Phase 1 preserved the local sources and reconciled them with upstream `62169eb`. Paths below start at the repository root unless the section specifies a different base.

| If you want to… | Start here |
|---|---|
| Understand the demo and what it proves | [Follow INC-101](#follow-inc-101) |
| Find a folder, owner or design decision | [Repository map](#repository-map) |
| Trace retrieval, prompting and validation | [Part A](#part-a-memory-and-diagnosis) |
| Compare the incident formats or inspect the sample data | [Fixtures and contracts](#fixtures-and-contracts) |
| Trace a browser action to its stored result | [Part B](#part-b-application-and-workflow) and [HTTP API](#http-api) |
| Understand an approval or blocked deployment | [Prevention](#prevention) |
| Set up the project or choose a safe test command | [Local development](#local-development) and [scripts](#scripts-and-external-effects) |
| Pick up unfinished work | [Verification](#verification) and [integration priorities](#integration-priorities) |

## Follow INC-101

A checkout deployment raises payment retries from 3 to 20. Payment requests jump fivefold and database connections saturate. The immediate symptom suggests adding connections. Historical incident `INC-017` explains the risk. Increasing the pool drove database CPU from 62% to 94%. Disabling batch retries and rolling back worked. `INC-024` supplies a second retry incident in another service.

The intended diagnosis considers competing causes. Lock waits after a migration point toward `INC-023`. TLS failures with normal database metrics point toward `INC-029`. An alert as sparse as `INC-102` should elicit low confidence and specific requests for evidence. ScarTissue recommends actions for an engineer to review. It has no connection to a real deployment pipeline, rollback mechanism or production infrastructure.

### Walk through the local demo

Use a fresh **Part B** database and the startup instructions under [Local development](#local-development). The following describes the path in the source. A previous approval in the same database changes the first result.

1. Open the workspace at [localhost:5173](http://localhost:5173). The initial selection is `INC-101`. Choose **Memory on** and **Run diagnosis**. The UI sends an `on` request followed by an `off` request and displays both snapshots. The fake service picks retry amplification in both. The `on` result adds the failed-pool warning, higher confidence and simulated sources.
2. Open **Deployment checks**, select `deploy-search-015` and choose **Evaluate deployment**. With no active rules expect a pass. The API stores the decision and never executes a deployment. Close the dialog.
3. Choose **Record resolution**. Review the editable INC-101 example, select **Propose a retry budget rule for review**, keep the threshold at five and choose **Save resolution**. The new proposal opens in Deployment checks. Choose **Run backtest**. The checkout and search cases should show Block and the safe control should show Pass. The proposal is still inactive.
4. Enter a reviewer name and choose **Approve rule**. Evaluate `deploy-search-015` and `deploy-901` again. Both should be blocked with source `INC-101`. The safe control `deploy-safe-001` should pass. Reload and use **Review rule** to inspect the saved approval. A named reviewer can disable an active rule or reject a pending proposal.
5. Inspect `INC-023`, `INC-029` and `INC-102` separately to compare the fake diagnosis branches. Changing incidents clears the comparison, deployment result and local proposal controls, then loads the selected timeline.

**Local learning demonstration.** Submit a correction for INC-017 and rerun INC-101 in memory-on mode. Both involve the same checkout deployment change. Confirm the new source document, compare memory-off, then try the unrelated TLS case. SQLite keeps the retained rows across API restarts. This verifies the local simulation only.

## Repository map

### Which document governs what?

| File | Role |
|---|---|
| [Developer brief](../ScarTissue-Developer-Brief.md) | Product problem, the four capabilities of diagnosis, explanation, learning and prevention, example story and judging goals. |
| [Architecture](../ScarTissue-ARCHITECTURE.md) | Target component boundaries, ownership of state, incident and rule lifecycles, trust boundaries, failure handling and design decisions. |
| [Build guide](../ScarTissue-BUILD-GUIDE.md) | Original implementation sequence, sample schemas and code, tests, demo preparation and recovery ideas. Many paths and commands describe a future combined tree. |
| [CLAUDE.md](../CLAUDE.md) | Part A working agreement, limits on changes, provider safety and reporting requirements. Its SDK notes distinguish signature checks from live evidence. |
| [Team prompt](TEAM_PROMPT.md) | Shared plan for the two developers. Sections 3, 10 and 16 settle design choices, HTTP naming and shared contracts. Sections 14–15 assign work, and 17–19 cover milestones, completion and open issues. |
| [Part B README](../Part-B/README.md) | Local application setup from inside `Part-B/`. The three design documents alongside it duplicate the root versions, including the brief with `(1)` in the filename. |

Use the team agreement for the **target** and the relevant entry point for **current behavior**. For example, the team chose Hindsight `recall` followed by the application's own LLM client. Earlier examples use `reflect`. The current HTTP request uses `POST …/diagnoses` with a `mode` field. Earlier examples show `/diagnose` or a `memory_enabled` boolean.

### Folder responsibilities

| Path | Purpose and relationship to the rest of the project |
|---|---|
| [`Part-A/backend/app/`](../Part-A/backend/app/) | Part A library. `contracts.py` defines the proposed service boundary. `fixture_schema.py` validates the richer postmortem records used for data preparation. |
| [`Part-A/backend/app/integrations/`](../Part-A/backend/app/integrations/) | Hindsight and Groq adapters. Network behavior and provider-specific response handling belong here. |
| [`Part-A/backend/app/services/`](../Part-A/backend/app/services/) | Assembles evidence, runs diagnosis, checks citations and caps confidence. Also contains independent offline fakes. |
| [`Part-A/backend/app/prompts/`](../Part-A/backend/app/prompts/) and [`rendering/`](../Part-A/backend/app/rendering/) | Build the model input and human-readable documents for retention, respectively. |
| [`Part-A/backend/fixtures/`](../Part-A/backend/fixtures/) | Synthetic incidents, runbooks with outcomes and the generated scale dataset. |
| [`Part-A/backend/scripts/`](../Part-A/backend/scripts/) | Data generation, provider checks, seeding, reset and staged experiments. Some entry points contact paid services or delete remote state. |
| [`Part-A/backend/tests/`](../Part-A/backend/tests/) | Part A offline tests and network restrictions. [`pytest.ini`](../Part-A/pytest.ini) in Part A adds the current project to the Python path. |
| [`.github/workflows/`](../.github/workflows/agent.md) | Offline CI checks for project folders, both Python suites and frontend build. |
| [`docs/`](./) | Team agreement and this working-tree guide. |
| [`Part-A/eval/results/`](../Part-A/eval/results/) | Output of staged provider experiments. It includes a live Hindsight smoke result and the original incomplete model comparison. |
| [`Part-B/backend/app/`](../Part-B/backend/app/) | FastAPI entry point, environment settings, SQLModel engine and a second copy of the contracts. |
| [`Part-B/backend/app/routes/`](../Part-B/backend/app/routes/) | HTTP handlers for incidents, diagnoses, learning, memory, rules, deployment evaluation and demo reset. |
| [`Part-B/backend/app/services/`](../Part-B/backend/app/services/) | Reads local fixtures, selects local memory or the offline Hindsight worker and implements learning, approval and evaluation persistence. |
| [`Part-B/backend/app/models/`](../Part-B/backend/app/models/) | SQLModel tables in `database.py`. `api.py` re-exports the Part B contracts. |
| [`Part-B/backend/app/prevention/`](../Part-B/backend/app/prevention/) | Pure comparison and decision logic. `schema.py` re-exports rule types from the Part B contracts. |
| [`Part-B/backend/fixtures/`](../Part-B/backend/fixtures/) and [`tests/`](../Part-B/backend/tests/) | Web demo incidents, deployment examples and tests of API, workflow, fake diagnoses and deterministic checks. |
| [`Part-B/frontend/`](../Part-B/frontend/) | React, TypeScript and Vite application. [`src/`](../Part-B/frontend/src/) contains the entry point, workspace, API helper, CSS and type declarations. |
| `.claude/`, `.git/`, `.gitignore` files | Local assistant configuration, version-control metadata and exclusions. The root and Part B each have ignore rules. |

Virtual environments, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `*.egg-info/`, `*.tsbuildinfo`, local databases and build output are generated state. The frontend's `package.json` and lockfile live in `Part-B/frontend/`. Run npm commands only from that directory. Two empty lockfiles outside it were removed from the working tree during Phase 1.

### Ownership

Part A owns memory, diagnosis, prompts, rendering, incident and runbook fixtures, experiments and related tests. Part B owns the HTTP application, SQLite, workflow, rule engine, deployments, frontend and README. The team reserves service contracts, the incident schema, learning and rule requests, renderer interfaces and the learning-curve format for joint review. The agreement calls for small changes with tests on `feat/a-*` or `feat/b-*` branches and joint approval of shared changes.

## Part A memory and diagnosis

The entry point for a diagnosis is [`DiagnosisService.diagnose(incident, mode)`](../Part-A/backend/app/services/diagnosis_service.py). Its caller supplies a memory service and a diagnosis client. `assemble()` can build a prompt independently. Calling `diagnose()` without a client raises a runtime error. There is no Part A `app.main`, database or route registration.

```text
Incident + MemoryMode
  → assemble current incident, history and allowed citation IDs
  → build_diagnosis_prompt
  → GroqDiagnosisClient.diagnose
  → parse DiagnosisOutput
  → validate supporting IDs and cap confidence
  → DiagnosisResult returned to caller
```

### What changes between modes

| Mode | Part A history input | Part B browser behavior |
|---|---|---|
| `off` | Empty history. Current incident still goes to the shared prompt. | Heuristic diagnosis without memory evidence. |
| `on` | One call to the memory service. Mapped facts enter the prompt and result. | Fake recall. The UI also requests an `off` comparison. |
| `full_context` | The same nine postmortems used for seeding, excluding the target when it is historical. | Uses all eligible local seed summaries and cites only matching incidents. Excludes saved learning and bypasses recall. |

The comparison asks whether selective recall adds value over current evidence alone or pasting the available history into the prompt. Part A keeps the instructions, current incident, generation settings and response model common. The history block label and contents change. `full_context` lists the historical source incident IDs supplied in the prompt. Only `on` populates memory evidence and recalled fact IDs. It takes whole, source-linked facts in recall order that fit a 4,200-character JSON history budget. The prompt includes text and incident IDs. The result keeps the selected facts with their full provenance. If all returned facts are unusable the service raises MemoryUnavailable.

### Evidence and memory

1. [`build_recall_query`](../Part-A/backend/app/services/memory_service.py) combines service, environment, up to four symptoms, the deployment change, selected retry/error/lock/TLS/CPU metrics and the payment request multiplier. It normalizes whitespace, omits raw logs and truncates to 1,200 characters. This approximates the team’s token budget. It does not count tokens.
2. [`HindsightMemoryService`](../Part-A/backend/app/integrations/hindsight_memory.py) requests `world`, `experience` and `observation` facts with budget `mid`, `max_tokens=4096`, source facts requested, and `all_strict` matching on `org:demo` for cross-service history. The adapter maps fact ID, document ID, incident ID, text, type and occurrence times. It first looks for an incident ID in metadata, then parses a `seed:` or `incident:` document ID.
3. The mapper accepts results, items, facts or memories. It deduplicates available source facts by ID. A valid empty response is distinct from a malformed response. Unavailable and malformed responses raise `MemoryUnavailable`.
4. `retain()` passes a `MemoryDocument` with content, timestamp, stable ID, string metadata and tags to the configured bank with `retain_async=False`. It checks success, bank and synchronous completion before returning the ID. Listing paginates and filters by mapped incident ID to include corrections as well as seeds.
5. [Bank reset](../Part-A/backend/app/integrations/bank_reset.py) checks the nine seed IDs and content hashes before deleting demo. The adapter requires `bank_id=scar-tissue-demo` and explicit `allow_demo_reset=True`. It waits after confirmed deletion, clones data and configuration without history, polls the source operation and verifies target hashes. A failed clone may leave demo absent. See [reset limitations](hindsight-findings.md#disposable-reset).

[`renderers.py`](../Part-A/backend/app/rendering/renderers.py) turns mappings into deterministic text. A postmortem includes symptoms, root cause, explicitly failed and successful attempts with verification, applicability, contradictions and prevention. Other outcome labels, including `UNKNOWN`, do not enter those two groups. The shared corpus builder appends only the runbook outcomes associated with each source incident. Corrections and resolutions have separate renderers so the original history can survive later changes.

### Prompt, model and result validation

- [`prompts/diagnosis.py`](../Part-A/backend/app/prompts/diagnosis.py) serializes observation-time fields only into a `CURRENT_EVIDENCE` data block and puts history in `HISTORY_<mode>`. It labels evidence as untrusted, requests competing explanations and missing checks, and forbids claims of execution. The prompt and provider use one nested schema derived from DiagnosisOutput. All fields must be present and unknown keys are rejected.
- [`GroqDiagnosisClient`](../Part-A/backend/app/integrations/llm_client.py) uses `LLM_MODEL`, temperature 0.1, a 4,096 completion-token ceiling, a 30-second default timeout and two SDK retries by default. It first requests strict JSON Schema using the Pydantic model. A recognized response-format rejection with HTTP 400 or 422 triggers a JSON-object request to the **same model**. For ordinary diagnoses, `FallbackDiagnosisClient.configured()` allows a single model switch on invalid output, timeout, unavailable model, rate limit or server failure. It disables SDK retries. Billing, authentication and permission failures propagate. Comparisons pin one model per run.
- Transport and provider errors map to `ModelUnavailable`. Truncated, empty, malformed or schema-invalid output raises `ModelOutputInvalid`. [`DiagnosisOutput`](../Part-A/backend/app/contracts.py) groups summary, low/medium/high confidence, hypotheses, recommended actions, approaches to avoid and missing evidence. Actions require `requires_approval=true`.
- [`validate_citations`](../Part-A/backend/app/services/diagnosis_logic.py) checks structured supporting IDs against the supplied historical sources. Numeric INC references in prose may also name the current incident. The orchestrator retains invalid output for inspection, returns `validation_failed` and forces low confidence. Consumers must check the status. ID membership alone cannot establish whether a fact supports a claim.
- Confidence is capped at `low` without a unique supporting historical incident or at least two populated current signals among symptoms, metrics, diagnostic evidence and deployment. Any stated contradiction limits high confidence to medium.
- `DiagnosisResult` wraps the output, mode, model ID, status, total latency in milliseconds, mapped evidence, recalled fact IDs and source incident IDs. Part A returns the value to its caller. Part B independently stores its own result snapshots.

[`services/fakes.py`](../Part-A/backend/app/services/fakes.py) provides Part A test doubles with fixed `INC-017` and `INC-024` evidence and a canned retry diagnosis. Its retained-document dictionary is separate from recall. Part B constructs its own fakes in a different file.

## Fixtures and contracts

All incident and deployment data are synthetic. The same ID can represent different details in the two backends. Compare [Part A incidents](../Part-A/backend/fixtures/incidents.json) with [Part B incidents](../Part-B/backend/fixtures/incidents.json) before joining records.

| Incident | Part A scenario | Part B availability |
|---|---|---|
| `INC-017` | Checkout retries, failed connection-pool increase, successful rollback | Resolved checkout precedent |
| `INC-024` | Retry amplification in orders | Resolved payments case |
| `INC-023` | Catalog migration and lock contention | Resolved checkout lock case |
| `INC-029` | Identity certificate expiry | Resolved checkout TLS case |
| `INC-030`, `INC-032` | Search cache stampede and media memory pressure | Absent |
| `INC-034`, `INC-031`, `INC-040` | Billing pool change that failed, corrected checkout policy and sparse profile evidence | Absent |
| `INC-101` | Main retry diagnosis comparison | Open checkout incident and UI default |
| `INC-102` | Sparse profile errors, request more evidence | Open checkout timeout |
| `INC-103` | Orders retry theory corrected to lock contention | Absent |
| `INC-104` | Instruction embedded in a log to test that logs remain untrusted | Absent |

Part A has **13** incidents. Both seeds use the first nine historical IDs listed above and hold out `INC-101` through `INC-104`. Part B has **six** selectable incidents. The [five runbooks](../Part-A/backend/fixtures/runbooks.json) cover retries, locks, TLS, cache and resource pressure. They associate steps and outcome labels with incident IDs.

The [scale fixture](../Part-A/backend/fixtures/incidents_scale.json) contains 100 generated cases, `INC-200` through `INC-299`. The generator uses a fixed random seed. Calendar arithmetic advances one day per incident from February 1 through May 11, 2026. A regression test parses every UTC timestamp and verifies one-hour durations.

### Why the backends cannot be joined by changing an import

| Boundary | [Part A contract](../Part-A/backend/app/contracts.py) | [Part B contract](../Part-B/backend/app/contracts.py) |
|---|---|---|
| Input file | Object with an `incidents` array | Top-level array |
| Incident | Severity string, string logs, metric mapping and deployment dictionary with `id` and `change` in the fixtures | `SEV1`–`SEV3`, summary, status, arrays of timed log entries and named metrics, optional typed deployment with `deployment_id` and `change_summary` |
| Incident history | Attempts, diagnostic evidence, cause, resolution and conditions are modeled. Fixture validation is stricter than the runtime model. | Workflow state starts with fixture status. Learning events go into separate SQL rows. |
| Evidence and mode | Required nullable document and incident IDs, free-form evidence type, Part A's own `MemoryMode` enum | Default-null IDs, restricted evidence type and a separate `MemoryMode` enum |
| Learning | Renderers take record and incident IDs, action and confirmed cause. | The service maps request names to the standalone Part A renderer file. Keep both directories in the checkout. No shared contract changed. |

Both packages import `app.*`. Whichever package Python resolves first can mask the other. Part A also uses identity checks such as `mode is MemoryMode.on`. Equal strings in separately defined enums do not share object identity. A combined build needs one agreed package boundary, common types or explicit conversion, and tests of all three modes.

**Evaluation boundary.** The prompt and recall query exclude outcome fields, free-form diagnostic labels, later log entries and unknown keys. The log cutoffs in Part A are reviewed against chronological fixture lines. Review them after any log change. Only the nine historical cases enter the two seeds and full context. Keep the bank clean when comparing modes.

## Part B application and workflow

All paths in this section start at `Part-B/`. The application is a single FastAPI process with a React client.

```text
frontend/src/App.tsx
  → frontend/src/api.ts
  → backend/app/main.py → routes/
      ├─ incidents and diagnoses → services/diagnosis_service.py → JSON and fakes
      ├─ learning → services/learning_service.py → SQLite and the selected offline memory service
      ├─ rules and checks → services/prevention_service.py → prevention/evaluator.py
      └─ reset → clear SQL tables and restore initial fake evidence
```

### Browser

[`index.html`](../Part-B/frontend/index.html) loads [`main.tsx`](../Part-B/frontend/src/main.tsx), which mounts React in Strict Mode. [`App.tsx`](../Part-B/frontend/src/App.tsx) owns state, request handlers, the `DiagnosisView` component and locally declared TypeScript types. [`styles.css`](../Part-B/frontend/src/styles.css) defines a responsive incident list and three panels for current evidence, diagnosis and historical evidence with deployment checks. This implementation uses plain CSS and local system fonts.

[`api.ts`](../Part-B/frontend/src/api.ts) prepends `VITE_API_URL`, defaulting to `http://localhost:8000/api`. It sends JSON with a 30-second timeout and reads API or validation errors. The UI displays symptoms, logs, deployment JSON, confidence, sources, actions, failed approaches and missing evidence. It omits some returned data, including the metrics list, structured contradictions, validation status and `needs_review` explanations.

[LearningPanel.tsx](../Part-B/frontend/src/LearningPanel.tsx) shows pending, failed and retained records separately. Use **Add correction** to record the wrong hypothesis, corrected fact, evidence, confidence and supersession. Use **Record resolution** to capture an action, outcome, verification and conditions. Only a successful outcome offers the optional retry-budget check. Each new draft has its own idempotency key. Unchanged resubmissions reuse the key. **Retry retention** replays the saved record by ID. **Review rule** opens the stored proposal by ID after refresh. Missing proposals show an error.

[Prevention.tsx](../Part-B/frontend/src/Prevention.tsx) loads saved rules and the three deployment examples from the API. The browser enables approval only after a successful preview for the selected rule and a nonblank reviewer name. The result panel distinguishes matching violations from type errors requiring review. Both can block a deployment. Client types are handwritten.

[LearningCurve.tsx](../Part-B/frontend/src/LearningCurve.tsx) fetches the saved offline evaluation independently from the current run. Open **View results by step** for exact counts. An unavailable report offers **Retry chart**. Incomplete comparisons offer **Retry diagnosis** and hide both columns until both responses validate. The server can still store the valid first result. **Reset demo** requires confirmation and clears all workflow data in the configured database. Use a dedicated demo instance. The chart and seed files remain unchanged.

### API process and storage

[`Part-A/backend/app/main.py`](../Part-B/backend/app/main.py) registers seven routers, configures CORS and initializes tables both on import and startup. [`database.py`](../Part-B/backend/app/database.py) creates the engine from `DATABASE_URL` at import time. Routes use SQLModel sessions directly. The default `sqlite:///./scartissue.db` resolves relative to the server's working directory.

| Store or [SQLModel table](../Part-B/backend/app/models/database.py) | What is actually saved |
|---|---|
| `fixtures/incidents.json` | Authoritative incident display and status. `load_incidents()` reads and validates this file on demand. No incident table advances a case from open through resolved. |
| `DiagnosisRecord` | New UUID, incident, mode, model ID, serialized result and creation time for each run. A GET by ID reads the snapshot. |
| `LearningRecord` | Kind, incident, serialized request, globally unique idempotency key, provider, bank, private document snapshot, memory status, document reference, actor and timestamps. |
| `RuleRecord` | Rule ID, full JSON, status, approver and approval time. The service keeps status in the JSON and a separate column. |
| `DeploymentEvaluationRecord` | Evaluation ID, deployment ID, decision, result JSON and time. The full input manifest is absent from the saved result. |
| `AuditRecord` | Event, source incident, request ID and time. Rule events store the actor, rule ID and status as JSON in the outcome. Approval also records the automatic backtest results. |
| Fake memory | Four seed facts and a projection of confirmed SQLite records. Demo reset clears learned rows. |

The [diagnosis service module](../Part-B/backend/app/services/diagnosis_service.py) selects the memory implementation at startup and keeps diagnosis local. Matching uses TLS, lock and retry signals. Retained lessons transfer to a different incident with the same service, environment and deployment change. A correction adds an explanation to verify at low confidence. Successful outcomes offer a conditional prior fix, while failed or partial actions are flagged. The matching logic is a simulation and cannot assess free-text claims.

### Learning, retries and document identity

1. [`routes/learning.py`](../Part-B/backend/app/routes/learning.py) checks that the incident exists. Requests need an idempotency key of 8–200 characters. Corrections describe the wrong hypothesis, corrected fact, supporting evidence, engineer confidence and optional supersession. Resolutions describe the cause, action, outcome, verification evidence, optional conditions and optional rule expression.
2. [`submit_learning`](../Part-B/backend/app/services/learning_service.py) looks up the key. For a new key it commits a `pending` record before attempting memory retention. The document ID is `incident:<incident_id>:<correction|resolution>:<record_uuid>`. A seed uses a different identity such as `seed:INC-017:postmortem`.
3. The service renders structured content using the standalone Part A renderer and requires a matching document ID before marking the row retained. Retention failure is retryable HTTP 503. A failed or pending write can be retried using the original request or by record ID.
4. A successful retained resolution with an expression proposes a rule per record. Failed and partial outcomes never create proposals. Rules still require approval.

**Retry scope.** Reusing a key for different content, incident, kind, provider or bank returns HTTP 409. Concurrent submissions share a per-key lock in the single-process demo. SQLite enforces unique keys and retries reuse the saved document. This does not provide distributed exactly-once delivery. Part B passed 24 tests against disposable SQLite, including concurrent corrections and resolutions.

## HTTP API

These are the **19 application routes** declared by Part B. All paths below include the `/api` prefix. Use `{id}` for an incident ID and `{rule}` for a rule ID. Interactive documentation is available at [localhost:8000/docs](http://localhost:8000/docs) when the backend is running.

| Method | Path | Request or effect |
|---|---|---|
| GET | `/api/health` | Returns `{"status":"ok"}`. Checks process liveness only. |
| GET | `/api/incidents` | All Part B incident fixtures. |
| GET | `/api/incidents/{id}` | One fixture or 404. |
| GET | `/api/eval/learning-curve` | Returns the validated offline source and ordered counts from the saved Part A report. Missing or corrupt reports return 503. |
| POST | `/api/incidents/{id}/diagnoses` | Send `{"mode":"on"}`, `off` or `full_context`. Returns `diagnosis_id`, `incident_id`, nested `output`, evidence and result metadata. |
| GET | `/api/incidents/{id}/diagnoses/{diagnosis_id}` | Retrieve a saved result for the matching incident. |
| POST | `/api/incidents/{id}/corrections` | Submit a `CorrectionRequest`. Returns record ID, memory status and document ID. |
| POST | `/api/incidents/{id}/resolution` | Submit a `ResolutionRequest`. Also returns the proposed rule when applicable. |
| POST | `/api/incidents/{id}/learning-records/{record_id}/retry` | Retry the persisted payload and document ID. Returns the original result for retained rows. |
| GET | `/api/incidents/{id}/learning-records` | Correction and resolution rows for that incident and memory destination, including legacy rows in local modes. |
| GET | `/api/memories?incident_id=INC-017` | Fake evidence for an optional incident filter. Omit the filter for all entries. |
| GET | `/api/preventive-rules?incident_id=INC-017` | Persisted rules for this source. Omit the filter for all rules. |
| POST | `/api/incidents/{id}/preventive-rules` | Submit a proposal with known sources including the path ID. Reject preactivation or approval metadata. Conflicting reuse of a rule ID returns 409. |
| POST | `/api/preventive-rules/{rule}/approval` | Send `{"approver":"demo-engineer"}` to activate a proposed rule. |
| POST | `/api/preventive-rules/{rule}/status` | A named actor may reject a proposal or disable an active rule. Invalid transitions return 409. |
| POST | `/api/preventive-rules/{rule}/backtest` | Isolated preview with would_block, would_pass, needs_review and per-deployment results. |
| GET | `/api/deployments` | Synthetic manifests used for backtesting and deployment checks. |
| POST | `/api/deployments/evaluate` | Send `{"deployment":{...}}`. Persists and returns the decision, violations and review items. |
| POST | `/api/demo/reset` | **Deletes all rows from all registered SQLModel tables** and resets fake memory. No golden bank clone runs here. |

Diagnosis failures return retryable detail with HTTP 502 for malformed output or invalid citations, and 503 for memory or model outages. Failed diagnoses are never saved. The team prompt places learning records at a top-level query endpoint. Use the nested route above for this checkout. HTTP exceptions typically use FastAPI's `detail` field, with application codes for missing incidents, diagnoses and rules (404), invalid transitions (409), invalid source membership (422) and submission failures (503). Request validation can produce a list in `detail`. The planned uniform `error` envelope with request IDs is unfinished.

## Prevention

The [Part B contract](../Part-B/backend/app/contracts.py) accepts a rule expression with 1–10 conditions under `all`. The demo resolution proposes this expression.

```json
{
  "all": [
    { "field": "retry_attempts", "operator": "gt", "value": 5 },
    { "field": "retry_budget", "operator": "not_exists" }
  ]
}
```

[`prevention_service.py`](../Part-B/backend/app/services/prevention_service.py) stores proposals, records approver and time on activation, filters active rules and saves decisions. [`evaluator.py`](../Part-B/backend/app/prevention/evaluator.py) checks the supplied manifest without a model or generated code.

- Allowed fields are `service`, `retry_attempts`, `retry_budget`, `timeout_seconds`, `connection_pool_size` and `feature_flags.batch_retries`. Paths come from an explicit mapping.
- Allowed operators are `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `exists` and `not_exists`. Missing and null both satisfy `not_exists`. A budget of zero counts as present. A missing field fails ordinary comparisons.
- All conditions must match for a violation. Ordered comparisons require numbers and exclude booleans. A numeric type mismatch creates a `needs_review` item. Any violation **or** review produces `BLOCKED`. Otherwise the decision is `PASS`.
- A violation includes rule ID, name, readable matched conditions and source incident IDs. The evaluator skips any rule whose status is not active.

Expected outcomes for [`deployments.json`](../Part-B/backend/fixtures/deployments.json) with only the example rule active follow directly from the two conditions.

| Deployment | Service | Attempts | Budget | Expected decision |
|---|---|---:|---:|---|
| `deploy-901` | checkout | 20 | null | BLOCKED |
| `deploy-safe-001` | checkout | 3 | 5 | PASS |
| `deploy-search-015` | search | 18 | null | BLOCKED |

The third deployment shows why the lesson can apply across services. The expression has no service condition. The backtest evaluates one transient copy against each fixture without changing rule state or writing deployment evaluations. A separate deployment check evaluates all approved active rules and persists the decision.

**Approval boundary.** Both proposal paths validate operands using the [local schema](../Part-B/backend/app/prevention/schema.py). Service names require text and batch retry flags require booleans. Ordered comparisons require numbers. Approval backtests again, checks for review errors and atomically saves the approver, UTC timestamp and matching audit records. Competing reviews cannot both succeed. Rejection is terminal. Disabling preserves approval history. Legacy active rows lacking approval columns cannot enforce. Reviewer names are supplied by the local user. There is no authentication layer.

Phase 4 backend verification passed 60 tests on isolated SQLite. [Lifecycle tests](../Part-B/backend/tests/test_rule_lifecycle.py) compare all three preview decisions against enforcement, verify the proposed and disabled controls and check approval provenance, duplicate submissions and competing reviews.

## Local development

Use Python 3.11 or newer and separate environments for the two backends. Part A pins pytest 9.2.0. Part B requests pytest 8.x. Run their suites in separate Python processes so their `app` imports stay isolated. The frontend lockfile's Vite entry requires Node `^20.19.0 || >=22.12.0` and the project uses npm.

The PowerShell examples below each start at the repository root. Create one ignored `.venv` inside each backend. The setup commands below use Python 3.12 and invoke each environment directly. On Linux or macOS use `.venv/bin/python` in place of `.venv\Scripts\python.exe`.

### Part A offline checks

Use a shell without exported `HINDSIGHT_API_KEY` or `LLM_API_KEY`. The offline test fixture refuses either credential and blocks outbound socket connections except loopback.

```powershell
Set-Location Part-A/backend
$venv = Join-Path (Get-Location) '.venv'
python -m venv $venv
$python = Join-Path $venv 'Scripts\python.exe'
& $python -m pip install -r requirements.txt
& $python -m pip check
$testTemp = Join-Path $env:TEMP "scartissue-check-$([guid]::NewGuid())"
& $python -m pytest -q tests --basetemp $testTemp
& $python -B scripts/generate_scale_set.py --check
```

[`requirements.txt`](../Part-A/backend/requirements.txt) pins Groq, hindsight-client, Pydantic, python-dotenv and pytest. Use module invocation from `Part-A/backend/` for scripts that import `app`, for example `& $python -m scripts.seed`. Review the [script effects](#scripts-and-external-effects) first. The scale check uses only the standard library.

### Part B API

```powershell
Set-Location Part-B/backend
$venv = Join-Path (Get-Location) '.venv'
python -m venv $venv
$python = Join-Path $venv 'Scripts\python.exe'
& $python -m pip install -e ".[test]"
& $python -m pip check
$env:DATABASE_URL = "sqlite:///./demo-$([guid]::NewGuid()).db"
& $python -m uvicorn app.main:app --reload --port 8000
```

The [Python manifest](../Part-B/backend/pyproject.toml) includes FastAPI, Uvicorn, Pydantic, pydantic-settings, SQLModel and HTTPX. The command selects a new demo database. Reuse that URL to keep its approvals across sessions. Check [API health](http://localhost:8000/api/health) after startup.

### Offline Hindsight integration

Part B defaults to `DEMO_MODE=fake`. Choose `hindsight_offline` to exercise Part A's Hindsight adapter and the pinned Python SDK with a simulated transport. The diagnosis itself stays deterministic. Unknown values including `live` stop Part B at startup. A provider key or bank setting cannot enable live calls. Keep Part A CLI settings in a separate terminal.

Prepare the virtual environments in [Part A offline checks](#part-a-offline-checks) and [Part B API](#part-b-api). Stop any previous demo API on port 8000. From the repository root, start the alternate mode with a new database.

```powershell
Set-Location Part-B/backend
$env:DEMO_MODE = "hindsight_offline"
$env:DATABASE_URL = "sqlite:///./demo-$([guid]::NewGuid()).db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the [browser](#part-b-browser) as usual. Follow the [rehearsal](demo-recovery.md) and inspect [INC-101 memories](http://localhost:8000/api/memories?incident_id=INC-101) after saving a resolution. To return to the default, set `$env:DEMO_MODE = "fake"` in the Part B terminal and restart the API.

- [The bridge](../Part-B/backend/app/services/offline_hindsight.py) converts the current metrics, deployment and symptoms to Part A's input format. Raw logs and resolution fields stay out of recall. Memory off and full context bypass the worker.
- [The worker](../Part-B/backend/app/services/hindsight_worker.py) runs once per operation in Part A's virtual environment. Both packages are named `app`, so only Part A loads in the worker. It receives JSON on standard input and an allowlist of OS environment variables. It blocks network access before importing the SDK. The fixed offline bank and synthetic transport never access a provider.
- The existing local matcher supplies candidate facts. Part A builds the bounded query, calls the SDK and maps the response. The local transport checks query scope, handles paginated listing and verifies synchronous retention including document ID, tags, event time and metadata. Only SQLite persists learning. A retained record in this mode confirms a simulated acknowledgement. Reset clears the local demo and never invokes a bank operation.
- Empty recall is a successful result. A missing worker, timeout, invalid response or unexpected fact produces a retryable HTTP 503. Check both environments and retry the same saved learning record. A missing SDK installation can leave the health endpoint green because it only checks API liveness.
- [Offline integration tests](../Part-B/backend/tests/test_hindsight_offline.py) cover the SDK round trip, restart, retry, empty results, failure handling and the network guard. The full Part B suite passed 83 tests. A browser rehearsal exercised the comparison, lock control, resolution, rule approval, risky and safe deployments and reuse of the retained fix. These checks leave server-side extraction, ranking, live retention and remote reset unverified. Live calls require separate approval.

### Part B browser

In another terminal, use the [frontend manifest](../Part-B/frontend/package.json) and its lockfile.

```powershell
Set-Location Part-B/frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The browser default and CORS origin both use `localhost`. If the development server chooses a different origin, set `FRONTEND_ORIGIN` in the backend shell before starting it. For a production build, `npm run build` runs `tsc -b` and `vite build`. For a type check without build output, use `node node_modules/typescript/bin/tsc --noEmit --project tsconfig.json`.

### Part B tests

**Use a dedicated test process and database.** [`test_workflow.py`](../Part-B/backend/tests/test_workflow.py) calls the reset route before each test. Running the suite against the default or a shared database can erase prior diagnoses, learning records, rules and evaluations. Install both backend environments first. The offline SDK tests need Part A's .venv. Use a separate PowerShell terminal.

```powershell
Set-Location Part-B/backend
$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
$testDb = Join-Path $env:TEMP "scartissue-test-$([guid]::NewGuid()).db"
$env:DATABASE_URL = 'sqlite:///' + $testDb.Replace('\', '/')
& $python -m pytest -q tests
```

### Configuration and trust boundaries

| Setting | Reader and meaning |
|---|---|
| `HINDSIGHT_API_URL`, `HINDSIGHT_API_KEY` | Part A provider scripts use these to create a Hindsight client. The adapter takes an injected client. |
| `HINDSIGHT_BANK_ID` | The staged diagnosis reads `--bank`, then this variable, then defaults to `scar-tissue-golden`. The live seed targets golden explicitly. Part B ignores this setting in both local modes. |
| `LLM_FALLBACK_MODEL` | Sets the optional secondary for Part A. The agreed `qwen/qwen3-32b` was missing from the account listing. Set an available ID explicitly for failover. |
| `LLM_API_KEY`, `LLM_MODEL` | Both are required by Part A's Groq client. In Part B, `LLM_MODEL` only labels the fake result, defaulting to `fake-diagnosis-v1`. |
| `DEMO_MODE`, `ENVIRONMENT` | Part B defaults to fake and development. Only fake and hindsight_offline are supported in Part B. Part A's diagnose CLI reads DEMO_MODE from the process and defaults to replay. A live request requires both DEMO_MODE=live and the explicit --live flag. |
| `DATABASE_URL`, `FRONTEND_ORIGIN` | Part B database engine and allowed browser origin. Set before importing the app. |
| `VITE_API_URL` | Frontend API base, including `/api`. Only public configuration belongs in the browser. |

Part A's provider scripts refer to `Part-A/backend/.env`. Part B includes a [configuration template](../Part-B/.env.example), while [its settings](../Part-B/backend/app/config.py) use process environment variables. Keep credentials server-side, out of Git, logs, screenshots and submitted output. Use synthetic data throughout. Treat fixture logs, retrieved memories and model text as untrusted. A recommendation authorizes no remediation. The project agreement requires approval before bulk credit use or bank or document deletion. Routine checkpoint pushes to the working branch are authorized.

## Scripts and external effects

Paths below are relative to [`Part-A/backend/scripts/`](../Part-A/backend/scripts/). A dry run can still write a local report. Live provider calls, remote reset and bulk seeding are unnecessary for the Part B demonstration.

| Entry point | Behavior to know before running |
|---|---|
| [`generate_scale_set.py`](../Part-A/backend/scripts/generate_scale_set.py) | `--check` compares the generated text with the fixture and prints a checksum. Without it, the script writes the scale file. |
| [`check_keys.py`](../Part-A/backend/scripts/check_keys.py) | Makes live Groq model-list and Hindsight bank-list requests when configured. Reports status without key values. It can exit zero even when a provider check fails. |
| [`hindsight_smoke.py`](../Part-A/backend/scripts/hindsight_smoke.py) | Live by default. Exercises duplicate writes, preservation of failed outcomes, tag filters, timing and bank instructions on two banks. Writes `_smoke_output.json`. Optional cleanup deletes banks created by this run. |
| [`seed.py`](../Part-A/backend/scripts/seed.py) | Defaults to a local plan in `_seed_output.json`. Renders **nine reviewed** incidents with stable IDs. Accepts only the golden bank. Live mode requires a client supplied by a caller. |
| [`diagnose.py`](../Part-A/backend/scripts/diagnose.py) | Replays a recorded INC-101 mode by default. Explicit live use enables the fallback client and reads Hindsight only in memory-on mode. |
| [`reset_check.py`](../Part-A/backend/scripts/reset_check.py) | Prints a plan by default. With separate approval, checks two clones, a test marker and cleanup in disposable banks. Up to 24 operations including cleanup. Requires a private journal and reports same-ID rejection separately from fresh-ID restoration. |
| [`reset_memory.py`](../Part-A/backend/scripts/reset_memory.py) | Defaults to a local plan in `_reset_output.json`. Live operation needs an injected client and deletion confirmation. Restricts source to golden and target to demo. Deletes demo before cloning. Avoid live use because the ID may be rejected. |
| [`live_gate.py`](../Part-A/backend/scripts/live_gate.py) | Requires `--stage` with `bake_off`, `smoke`, `seed` or `diagnose`. Defaults to a printed plan with zero provider calls. Live stages write to `Part-A/eval/results/`. The smoke and seed reports use `live_gate_<stage>.json`. |

The staged seed creates golden, retains nine historical documents and repeats the first two IDs. The staged smoke test creates a fresh bank, checks document count after two writes and checks failed-fix evidence. Deletion requires explicit `--cleanup` authorization. The [model comparison](../Part-A/backend/scripts/model_comparison.py) rotates INC-101 through INC-104 in memory-off mode for 20 attempts per model. The 42-request ceiling includes at most one format switch per candidate. Run `python -m scripts.live_gate --stage bake_off --models openai/gpt-oss-120b qwen/qwen3.8-27b --pause 1` to inspect the plan. A live comparison writes `model_comparison.json` separately from the original failure. The [diagnosis check](../Part-A/backend/scripts/diagnosis_check.py) runs INC-101 through DiagnosisService in three modes, with a pinned model and no SDK retries. Preview the disposable-bank run with `python -m scripts.live_gate --stage diagnose --temporary --cap 10 --pause 36`. Live use needs provider and deletion approval. This option creates a fresh bank, seeds twice by batch, checks document IDs, recalls once and cleans up. Omitting `--temporary` reads the configured bank without modifying it.

## Verification

### Part A provider checks

See the [Hindsight results](hindsight-findings.md) for the six-operation live smoke run.

### Continuous integration

[ScarTissue CI](../.github/workflows/ci.yml) runs on pushes, pull requests and manual dispatch. Each job starts from a clean checkout with read-only repository access. The workflow checks that every tracked folder has an `agent.md`, tests Part A with its pinned dependencies and reproducible scale fixture, tests Part B against a fresh SQLite file and builds the frontend from its npm lockfile. The Python jobs use 3.12 in separate environments. The Part B job also prepares Part A's virtual environment for offline SDK tests. The frontend job uses Node 24.

Use the [workflow runs](https://github.com/bhaikar/ScarTissue-/actions/workflows/ci.yml) to check the commit SHA and all four results. The workflow does not access live providers, use a shared database or exercise the browser. A reproducible fixture can still have invalid dates.

### What the tests cover

| Suite | Coverage in the source |
|---|---|
| [Part A tests](../Part-A/backend/tests/) | Contracts and fakes, incident and runbook structure, scale size, rendering, query bounds, prompt separation, untrusted log text, citation checks, confidence caps, provider response mapping, model parsing and fallback, staged plans, credential redaction, network guards, simulated billing failure, duplicate seed and repeated reset with fakes. |
| [Part B tests](../Part-B/backend/tests/) | Health, incidents and 404s, fake diagnosis and insufficient evidence, rule allowlists, numeric and missing-field handling, proposed versus approved decisions, duplicate resolution keys and repeatable local reset responses. |
| Frontend | TypeScript configuration and build scripts are present. No browser or component test suite was found. |

### Local verification through Phase 1.5

| Check | Observed result |
|---|---|
| Python source inventory and syntax via `ast.parse` | Parsed all 38 Part A and 24 Part B Python sources under app, scripts and tests. Matched 15 declared HTTP routes. This check does not import dependencies. |
| JSON and incident identity | Parsed both incident sets, runbooks, scale data and deployments. IDs were unique within each set. All six B IDs occur in A. All runbook outcome IDs occur in the main A fixture. |
| `python -B Part-A/backend/scripts/generate_scale_set.py --check` | Matched the generator. The 72 previously invalid dates were corrected in Phase 2.1. |
| `node Part-B/frontend/node_modules/typescript/bin/tsc --noEmit --project Part-B/frontend/tsconfig.json` | Exit 0 with TypeScript 7.0.2. This checks types only. |
| Python environment isolation | Part A and Part B each use a separate Python 3.12.10 environment. Both passed `python -m pip check` and imported `app` from their own backend. The installed pytest versions were 9.2.0 and 8.4.2 respectively. |
| Part A offline tests | `python -m pytest -q tests` with a unique `--basetemp` directory passed all 48 tests in 5.97 seconds. An initial run had five temp-directory permission errors. |
| Part B backend tests | `python -m pytest -q tests` passed all 15 tests in 4.43 seconds against a new SQLite file. Three deprecation warnings concerned the Starlette test client and FastAPI startup hooks. |
| Production frontend | `npm ci` followed by `npm run build` succeeded with Node 26.13.0 and Vite 8.3.8. The build emitted HTML, CSS and JavaScript under the ignored `dist/` directory. |
| Live services and UI | No live provider calls or browser walkthrough were run. Test resets targeted a disposable SQLite database. |

The corrected [strict output format](https://console.groq.com/docs/structured-outputs) was accepted by `openai/gpt-oss-120b` in one live memory-off INC-101 probe (1,730 ms). That confirms parsing for this call only. The first [model comparison result](../Part-A/eval/results/live_gate_bake_off.json) records one call, `ModelOutputInvalid` and an empty completed-stage list. It cannot establish a winning model, diagnosis quality, retrieval accuracy, a learning curve or a successful live demo. The offline prompt test checks where an injected instruction appears. It cannot establish how a live model will respond.

### Phase 2 model comparison

| Candidate | Schema-valid responses | Usable attempts | HTTP 429 | Median successful latency |
|---|---:|---:|---:|---:|
| [openai/gpt-oss-120b](../Part-A/eval/results/phase2_primary.json) | 12/12 | 12/20 | 8 | 1,884.5 ms |
| [qwen/qwen3.8-27b](../Part-A/eval/results/phase2_fallback.json) | 9/9 | 9/20 | 11 | 1,268 ms |

Both runs used strict JSON Schema, disabled retries and a one-second pause with 15 seconds of additional backoff on HTTP 429. The runs overlapped on one account. Schema validity tied and the primary delivered more usable responses in this sample. Keep GPT-OSS 120B as primary. Quotas and scheduling limit comparisons of availability. These figures say nothing about diagnostic correctness. The listed Qwen candidate was tested because the locked fallback was absent from the account listing. Its use requires an explicit override.

### INC-101 diagnosis check

The [first attempt](../Part-A/eval/results/phase2_diagnose_413.json) retained two batches but stopped at an HTTP 413 on the memory-on request. The [bounded retry](../Part-A/eval/results/live_gate_diagnose.json) completed every mode with GPT-OSS 120B. Both banks were cleaned up. Future live runs write `diagnose_latest.json` to preserve these reports.

| Mode | Historical sources supplied | Confidence | End-to-end time | Result |
|---|---:|---|---:|---|
| off | 0 | Low | 1,763 ms | Led with database saturation. Included retry policy as a possible cause. |
| on | 7 | High | 3,953 ms | Cited INC-017, INC-024 and INC-031 for retry amplification. Warned against increasing the pool. |
| full_context | 9 | Medium | 2,155 ms | Cited the same three supporting incidents and warned against increasing the pool. |

All three passed ID membership checks. The memory-on answer described historical similarity as confirmation, which overstates the evidence. Review proposed actions and verify the current cause independently. One example cannot establish a general improvement.

### Replay and reset

From `Part-A/backend/` with its virtual environment active, use the following PowerShell commands for the offline demonstration.

```powershell
$env:DEMO_MODE = "replay"
python -m scripts.diagnose --mode off
python -m scripts.diagnose --mode on
python -m scripts.diagnose --mode full_context
```

[ReplayService](../Part-A/backend/app/integrations/replay.py) reconstructs each recorded prompt, checks its SHA-256 fingerprint, validates the saved model response and reruns citation and confidence checks. The displayed latency belongs to the original capture. A changed input, unsupported incident or mismatched model fails locally without provider access. This path demonstrates the recorded INC-101 scenario only. It does not measure new learning.

At Phase 2.8, `python -B -m pytest -p no:cacheprovider -q tests` with an isolated temporary directory passed 96 tests. All three replay commands returned valid results. Dependency and scale fixture checks passed. The [live reset experiment](hindsight-findings.md#disposable-reset) verified one clone. Immediate reuse failed with HTTP 400. Repeated reset passed only with offline doubles. No shared bank was changed.

| Phase 2 provider use | Groq requests | Hindsight operations |
|---|---:|---:|
| Smoke, schema probe and model listing | 2 | 6 |
| Two candidate runs | 40 | 0 |
| Initial and bounded three-mode comparisons | 5 | 12 |
| First disposable reset experiment | 0 | 11 |
| Total | 47 | 29 |

### Phase 3 learning

[Learning documents](../Part-A/backend/app/rendering/learning.py) use `incident:<incident_id>:<kind>:<record_id>`. Reuse the same local ID and timestamp for retries. A correction includes evidence, engineer confidence and whether the correction narrows or supersedes guidance. A resolution preserves failed, partial or successful outcomes, verification and limits. Neither the submission key nor proposed rules enter the diagnostic text.

The [learning check](../Part-A/backend/scripts/learning_check.py) holds the INC-105 orders-worker symptoms constant across an empty baseline, an INC-103 correction and its verified resolution. Run `python -m pytest -q tests/test_learning.py` from Part A for the offline proof. The test client introduces a lock hypothesis only when returned evidence includes lock contention. The assertions check provenance, citation, a changed hypothesis, distinct documents and cleanup. All 102 Part A tests passed. The [interrupted live check](hindsight-findings.md#phase-3-learning-check) provides no result for model quality.

### Phase 3 browser verification

The production build passed strict TypeScript checking and Vite bundling. A headless Chromium run used a disposable SQLite database and local API. At 1,440 px, saving an INC-017 correction, reloading the browser and diagnosing INC-101 surfaced the new correction in memory-on mode. At 390 px, the editable resolution, explicit rule approval, risky block and safe pass worked. The browser also recorded a failed outcome without a rule and retried a simulated failed write with the original record ID. Neither width had horizontal page overflow. No browser errors were observed.

### Phase 4 browser verification

The production build passed strict TypeScript checks and Vite bundling. Chromium used a disposable SQLite database on the loopback interface. With a threshold of five, the preview showed two blocks and one pass. Before approval the search fixture passed. After approval both risky fixtures blocked with INC-101 as the source and the safe control passed. Reload preserved the reviewer. Disabling the rule restored the search pass.

At a threshold of nineteen, only the checkout case would block. Rejecting this second proposal left the deployment checks inactive after reload. The browser test also simulated an unavailable rule and verified that the dialog did not select an unrelated rule. Desktop and phone checks at 1,440 and 390 pixels found no horizontal overflow or page errors.

### Phase 5 evaluation

Run `python -m scripts.evaluate --check` from Part A to compare against the [saved report](../Part-A/eval/results/offline_evaluation.json). Omit the flag to regenerate it. The [runner](../Part-A/backend/scripts/evaluate.py) checks identical results over three repetitions and saves one structured result per scenario and mode. Reproduction excludes generation time and local timing. The 107 offline tests passed, including unavailable memory, malformed output, reset, retry and injected log checks.

The [offline baseline](../Part-A/backend/scripts/offline_baseline.py) ranks whole documents by shared words and applies simple signal checks to the assembled prompt. Its fixed rubric checks retry amplification with a cited failed-pool precedent, lock and certificate controls, sparse evidence, the injection case and transfer of the INC-103 correction to INC-105. The three runs of six scenarios per mode produced identical results. Off passed 4/6, on passed 6/6 and full context passed 5/6. Off lacks both kinds of historical evidence. Full context has the original nine postmortems but lacks the later correction. These counts describe a simulation with different evidence available to each mode. They cannot measure general accuracy, retrieval quality or live prompt injection resistance.

The curve rechecks all six scenarios at each step. It starts empty, adds nine reviewed postmortems in timestamp order and counts the correction and resolution for INC-103 as a single additional incident. The final prompt size experiment added 100 generated documents. The bounded history used 7,548 prompt characters compared with 50,203 for full history. Scale examples never enter the scenario runs. Archived INC-101 results and original latencies are listed separately. The run cost no new provider credits.

### Phase 5 demo verification

The [rehearsal guide](demo-recovery.md) covers setup and failure recovery. The [captioned backup](ScarTissue-Phase5.webm) shows a separate local run of the same production build. The 72 backend tests passed against disposable SQLite, including retryable diagnosis errors, citation rejection, full context and a missing or corrupt report. Type checking and the production build passed. Chromium checks at nine widths from 320 to 1440 pixels covered the responsive layout. Separate browser checks exercised missing chart recovery, memory outage, malformed comparison, reset confirmation and the deployment review controls.

Three consecutive rehearsals started from reset. Each verified the INC-101 comparison, INC-023 negative control, the search deployment passing before approval and blocking with INC-101 provenance after approval, the safe control passing, and reuse of the saved resolution on INC-017. The local exercise uses synthetic fixtures and simulated providers. The recorded reuse follows the order of the demonstration, independently of incident timestamps.

### Phase 6.2.1

[Evidence validation](../Part-B/backend/app/services/hindsight_evidence.py) checks mapped document and incident IDs, rejects conflicting fact IDs and excludes the current incident. An unlinked observation needs usable linked evidence in the result. Only complete local records drive the simulated recommendations. Extracted fragments stay visible as evidence without adding hypothesis support. The [tests](../Part-B/backend/tests/test_hindsight_evidence.py) include malformed links, negative outcomes and misleading labels. See Phase 6.2.4 for the live resolution check.

### Phase 6.2.2

[LiveHindsightMemory](../Part-B/backend/app/services/live_hindsight.py) is a verification-only transport. An explicit caller must supply the same temporary bank selected by the operator. Web startup accepts only fake and hindsight_offline. The isolated [worker](../Part-B/backend/app/services/hindsight_live_worker.py) uses Part A's implementation with one SDK attempt, an 18-second request timeout and a 25-second process deadline. An oversized listing fails instead of silently consuming another page. The worker has no bank administration operations. Demo reset rejects other transports before clearing SQLite. The [transport tests](../Part-B/backend/tests/test_hindsight_live.py) substitute the provider in a network-blocked child. This verifies local integration only. No provider credentials, credit checks, bank creation or live operations are needed for tests. Before any real verification, agree on budget, cleanup and a separate run log with the user.

### Phase 6.2.3

SQLite startup adds missing learning columns in a transaction. Pre-upgrade rows are marked `legacy_local` and remain visible in both local modes. A successful legacy receipt keeps that label. Retrying an unfinished legacy submission binds it to the selected local mode. Legacy data never establishes remote retention.

New records save the provider, optional bank and rendered document before retention. The timeline and local recall filter by destination. Receipts include the provider and bank. The private document snapshot stays out of API responses and preserves the original ID, content, tags, metadata and event time across retries. [Destination tests](../Part-B/backend/tests/test_learning_scope.py) cover migration, cross-bank conflicts and recovery with mocked acknowledgements. All 116 Part B tests passed on disposable SQLite with three deprecation warnings. These offline tests cover local persistence only.

### Phase 6.2.4

The [standalone verifier](../Part-B/backend/verify_hindsight.py) tested one synthetic INC-017 resolution through Part B's learning service and the isolated Part A worker. INC-101 recall went from zero to three facts. All three matched the independent listing by fact, incident and document ID. Duplicate submission reused the stored receipt without another request. The [live findings](hindsight-findings.md#phase-624---part-b-live-verification) and [redacted journal](hindsight-verification.json) cover eight Hindsight attempts including confirmed cleanup. No Groq calls were made. All 125 Part B tests passed offline with three deprecation warnings.

From Part B's backend, `python -m verify_hindsight` prints a zero-call preview. Live mode requires separate authorization for provider use and temporary-bank deletion, both live and cleanup flags, and a new journal path outside the repository. It uses Part A's Hindsight settings, an isolated SQLite database and a generated bank. Keep local journals private. The web app still accepts only the two local modes.

### Phase 6.3

The [diagnosis route](../Part-B/backend/app/routes/diagnosis.py) exposes `create_verification_app(memory, approved_model=...)` for an isolated, in-process test. Set a disposable DATABASE_URL before importing routes. The regular web app keeps its local diagnosis service. No request parameter enables provider access.

The [bridge](../Part-B/backend/app/services/groq_diagnosis.py) checks the pinned model against SCARTISSUE_APPROVED_MODEL and requires LLM_API_KEY before recall. It passes current observations and linked facts to the [worker](../Part-B/backend/app/services/diagnosis_worker.py) without forwarding database or Hindsight credentials. Only memory-on requests recall. Part A builds the prompt, limits ranked history, supplies the reviewed corpus for full context and validates citations. Invalid responses fail before the API saves a diagnosis. The worker deadline is 70 seconds. The pinned Groq client disables SDK retries but may issue a second request on explicit format rejection. Budget for both attempts per diagnosis.

The [offline tests](../Part-B/backend/tests/test_groq_diagnosis.py) use synthetic SDK responses and replace Hindsight transport. For INC-101 they exercise zero, one and nine history entries in off, on and full context respectively. They also check invalid citations, malformed output, provider failures and SQLite round trips. All 134 Part B tests passed with three deprecation warnings. See the live comparison below for the subsequent single-case check.

### Phase 6.3 live comparison

The [redacted comparison](diagnosis-comparison.json) covers one synthetic INC-101 case through the isolated Part B API with openai/gpt-oss-120b. All three saved diagnoses identified aggressive retries as the leading cause. Each response matched its SQLite snapshot. The source sets differ, so this run checks integration and provenance only. It cannot establish an accuracy gain.

| Mode | History presented | Hypothesis citations | Confidence | Successful request time |
|---|---|---|---|---|
| Off | None | None | Low | 3.469 s |
| On | Three facts from one verified resolution | INC-017 | Medium | 10.797 s |
| Full context | Nine reviewed fixture summaries | INC-017, INC-024, INC-031 | Medium | 4.672 s |

Times include worker startup and any recall. The first off and full-context attempts returned HTTP 503 in Part B after Groq returned responses. A Unicode arrow reproduced this error on Windows offline. The worker now escapes Unicode in JSON. The original failure cause remains uncertain. Only the two failed modes were repeated, using fresh disposable SQLite after bank cleanup and the same Groq attempt ledger. Both passed. Five Groq and nine Hindsight attempts included deletion and verified absence of the temporary bank. Billing was not measured.

From Part B's backend, `python -m verify_hindsight --compare-groq` previews the plan offline. Live runs require fresh approval, both existing live and temporary cleanup flags and a new private journal path. The verifier writes a separate .groq.jsonl ledger beside the main journal. Keep both outside the repository. Workers run sequentially and count each request before sending, including format fallbacks. Never restart a partial run with a fresh budget. The regular web app remains offline. All 135 Part B tests passed with three deprecation warnings.

### Phase 6.4

The [redacted live journal](learning-comparison.json) records one synthetic before-and-after comparison. The [Part B verifier](../Part-B/backend/verify_hindsight.py) adapted Part A's INC-103 and INC-105 scenario for its isolated API. Both memory-on diagnoses used the same INC-105 observations and openai/gpt-oss-120b. Between requests the verifier submitted an engineer correction through the INC-103 corrections endpoint. It recorded that retry tuning failed and lock contention was resolved by an index fix. Neither incident was added to the regular demo.

| INC-105 result | Before correction | After correction |
|---|---|---|
| Leading hypothesis | Query performance regression | Lock contention in the shared query |
| First recommended check | Examine query performance | Collect database lock wait statistics |
| History | Empty | Three linked facts from INC-103 |
| Confidence | Low | Medium |
| Diagnosis latency including recall | 10.812 s | 15.250 s |

The leading hypothesis newly identified locks and cited INC-103, meeting the criterion recorded before the first request. All three fact IDs matched an independent listing for the retained correction document. The original SQLite snapshot remained unchanged. The automated check matches lock terminology and a citation. Review the actual causes and actions for context. One pair cannot establish a general accuracy gain or rule out model variability.

The run used two of four Groq requests and eight of ten Hindsight requests including verified removal of the fresh bank. Billing was not measured. From Part B's backend, `python -m verify_hindsight --check-correction` previews the plan offline. Live use requires new approval for the requests and cleanup. The two diagnoses each allow one format fallback. Keep both private journals outside the repository. The [offline tests](../Part-B/backend/tests/test_verify_hindsight.py) cover missing citations, a baseline already mentioning locks, mismatched fact IDs and cleanup. All 139 Part B tests passed with three deprecation warnings.

### Phase 6.5

The [disposable reset experiment](hindsight-findings.md#disposable-reset) verified two copies under different IDs. Both matched all nine baseline document hashes. The second excluded the test marker. The [attempt report](reset-verification.json) shows that a deleted ID was rejected even after a delay and an empty lookup. Do not delete the shared demo bank to reuse its name. The team must review how a verified replacement would be selected and how SQLite receipts would remain scoped. The local Part B reset remains independent.

## Integration priorities

These are suggested next steps based on the observed implementation and the team's acceptance criteria. They describe remaining work.

1. **Review the shared boundary.** The feature branch now preserves both source trees. Align the incident and service contracts jointly. Preserve the UI's structured evidence and the renderer's outcome fields.
2. **Protect the evaluation boundary.** Review new fixture IDs, runbook outcomes and log cutoffs before adding examples to history.
3. **Connect real services behind the agreed interfaces.** The Phase 6.3 bridge passed a single-case live comparison. Validate citations against extracted facts and keep any new live use separately authorized. Keep a clearly labeled offline path.
4. **Verify learning after integration.** Exercise remote retries and coordinate local reset with the intended bank reset. Add authenticated reviewer identities before deployment beyond the demo.
5. **Demonstrate the result.** Rehearse the verified INC-105 comparison and INC-101 modes in the demo workspace. Verify the lock, TLS, sparse and injected-log controls. Repeat the three deployment checks after connecting real providers.
6. **Extend live verification when authorized.** Record additional independent model responses across scenarios, verify shared-bank selection and report measured provider latency and cost separately from the offline baseline.

The team brief also lists a live demo, repository, Hindsight explanation, Band AI desktop usage and individual article, post and video deliverables. The [team's open-items list](TEAM_PROMPT.md#19-open-items-to-resolve-before-building) leaves the deadline, official content guide and hosting decisions open. Their current status cannot be inferred from the source tree.
