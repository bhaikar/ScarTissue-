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

## Tests

Run the backend tests with an isolated database. The workflow suite resets every table in the configured database. From `Part-B/` in a new PowerShell window after installing the dependencies, run the following commands.

```powershell
Set-Location backend
$testDb = Join-Path $env:TEMP "scartissue-test-$([guid]::NewGuid()).db"
$env:DATABASE_URL = 'sqlite:///' + $testDb.Replace('\', '/')
.\.venv\Scripts\python.exe -m pytest -q tests
```

See the [project guide](../docs/PROJECT_GUIDE.md#part-b-tests) for full environment setup. For a clean frontend build, use `npm ci` and `npm run build` in `Part-B/frontend/`.

Initial Part B build uses fake memory and diagnosis services. Part A replaces these seams with Hindsight and the selected LLM service.

## Safety

- Synthetic incident data only.
- Credentials stay in environment variables.
- Rules use allowlisted fields and operators.
- Unapproved rules never evaluate.
- No generated code, shell commands, or dynamic expressions execute.
- Current evidence stays separate from recalled historical evidence.
