# ScarTissue

ScarTissue helps engineers learn from synthetic incidents, investigate failed fixes and turn approved lessons into deployment checks.

| Area | What runs here | Start here |
|---|---|---|
| [Part A](Part-A/README.md) | Python diagnosis library, Hindsight and Groq adapters, synthetic incidents and evaluation | [Offline checks](docs/PROJECT_GUIDE.md#part-a-offline-checks) |
| [Part B](Part-B/README.md) | FastAPI, SQLite, deterministic deployment checks and a React workspace | [Local API](docs/PROJECT_GUIDE.md#part-b-api) and [web app](docs/PROJECT_GUIDE.md#part-b-browser) |

Part B currently uses simulated memory and diagnosis. [Watch the captioned backup](docs/ScarTissue-Phase5.webm) or follow the [demo and recovery guide](docs/demo-recovery.md). The [INC-101 walkthrough](docs/PROJECT_GUIDE.md#follow-inc-101) shows how to compare the modes and test approval. The two Python packages each use the name `app`, so run them in separate environments and processes.

The [CI workflow](.github/workflows/ci.yml) checks folder guides, runs the two offline suites in isolated jobs and builds the frontend. See [verification details](docs/PROJECT_GUIDE.md#continuous-integration).

Read the [project guide](docs/PROJECT_GUIDE.md) for current behavior and [team agreement](docs/TEAM_PROMPT.md) for the target design. Follow the [checkpoint procedure](agent.md) for changes. Use synthetic data only and a disposable database for the Part B tests.
