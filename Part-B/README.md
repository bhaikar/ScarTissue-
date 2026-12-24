# ScarTissue

ScarTissue learns from production incidents, failed fixes, verified resolutions, and engineer corrections. Approved lessons become deterministic deployment checks.

## Part B local run

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[test]"
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Offline Hindsight mode

The default demo uses local fixtures. To exercise the real SDK with synthetic responses, prepare both backend environments and follow the [offline Hindsight setup](../docs/PROJECT_GUIDE.md#offline-hindsight-integration). Set DEMO_MODE=hindsight_offline before starting Part B. The worker blocks network access and the application rejects live mode. No provider keys are required.

## Tests

Prepare [Part A's virtual environment](../docs/PROJECT_GUIDE.md#part-a-offline-checks) for the SDK tests. Run the backend tests with an isolated database. The workflow suite resets every table in the configured database. From `Part-B/` in a new PowerShell window after installing the dependencies, run the following commands.

```powershell
Set-Location backend
$testDb = Join-Path $env:TEMP "scartissue-test-$([guid]::NewGuid()).db"
$env:DATABASE_URL = 'sqlite:///' + $testDb.Replace('\', '/')
.\.venv\Scripts\python.exe -m pytest -q tests
```

See the [project guide](../docs/PROJECT_GUIDE.md#part-b-tests) for full environment setup. For a clean frontend build, use `npm ci` and `npm run build` in `Part-B/frontend/`.

The diagnosis service is simulated in both local modes. SQLite stores the retained documents' identifiers and source records.

## Safety

- Synthetic incident data only.
- Credentials stay in environment variables.
- Rules use allowlisted fields and operators.
- Unapproved rules never evaluate.
- No generated code, shell commands, or dynamic expressions execute.
- Current evidence stays separate from recalled historical evidence.
