# Run ScarTissue locally

Use Part B for the web application. The default mode uses simulated memory and diagnosis. The optional `hindsight_offline` mode exercises the Hindsight SDK against a local synthetic transport. It does not contact Hindsight or Groq. Both modes need the Part A virtual environment for the worker used by the offline integration tests and mode.

## Prepare environments once

From the repository root, install the dependencies if the virtual environments are missing.

```powershell
Set-Location Part-A/backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

Set-Location ../../Part-B/backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"

Set-Location ../frontend
npm.cmd ci
```

## Start the API

Open a PowerShell terminal at the repository root. Set an isolated local database and select offline mode.

```powershell
Set-Location Part-B/backend
$env:DEMO_MODE = "hindsight_offline"
$db = Join-Path $env:TEMP "scartissue-demo-$([guid]::NewGuid()).db"
$env:DATABASE_URL = "sqlite:///" + $db.Replace('\', '/')
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host localhost --port 8000
```

Use `fake` for the default local mode by setting `$env:DEMO_MODE = "fake"` before starting the API. Stop a running server with `Ctrl+C` before changing its mode. Keep this API terminal open.

## Start the web app

Open a second PowerShell terminal at the repository root.

```powershell
Set-Location Part-B/frontend
npm.cmd run dev
```

Open [http://localhost:5173](http://localhost:5173). API health is available at [http://localhost:8000/api/health](http://localhost:8000/api/health), and the API reference is at [http://localhost:8000/docs](http://localhost:8000/docs).

## Walk through the demo

1. Select INC-101 and run **Memory on**. Compare its memory-off and memory-on results and inspect the linked historical documents.
2. Try INC-023 to see the lock-contention control.
3. Return to INC-101, record its verified resolution and propose the retry-budget rule.
4. Run the deployment backtest, enter a reviewer name and approve the rule. Check the risky search deployment and the safe checkout deployment.
5. Select INC-017 and rerun the diagnosis to inspect the retained resolution.

The chart is a saved six-scenario offline evaluation. It does not change with the records saved during this walkthrough. See the [demo recovery guide](docs/demo-recovery.md) for details and the [recorded backup](docs/ScarTissue-Phase5.webm).

## Offline checks

Run the tests in the Part B terminal from its backend folder. Tests reset tables in the configured database, so use a disposable database.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
```

To build the browser application, use another terminal in `Part-B/frontend`.

```powershell
node node_modules/typescript/bin/tsc --noEmit --project tsconfig.json
npm.cmd run build
```

Stop each development server with `Ctrl+C`.
