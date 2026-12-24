# ScarTissue demo and recovery

[Play the captioned backup](ScarTissue-Phase5.webm) in a WebM-capable browser. The silent 1 minute 40 second recording shows a local build at `7d21c6e` with synthetic incidents and an isolated SQLite database. Download it before presenting. No network or credentials are needed for playback.

## Rehearse locally

Install the [Part B API](PROJECT_GUIDE.md#part-b-api) and [browser dependencies](PROJECT_GUIDE.md#part-b-browser) first. Start two PowerShell terminals at the repository root. Keep both project folders in the checkout. Use a new database each time to preserve any previous demo.

```powershell
Set-Location Part-B/backend
$env:DATABASE_URL = "sqlite:///./demo-$([guid]::NewGuid()).db"
$env:FRONTEND_ORIGIN = "http://localhost:5173"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location Part-B/frontend
$env:VITE_API_URL = "http://localhost:8000/api"
npm.cmd run dev -- --host localhost --port 5173 --strictPort
```

Check [API health](http://localhost:8000/api/health) and open [the workspace](http://localhost:5173). Health checks liveness only. Verify the local demo label, an empty INC-101 timeline and the offline chart. **Reset demo** clears every workflow row in the configured database for all users. Confirm only on a disposable demo instance. It leaves the seed files, saved evaluation and any remote banks untouched.

## What to show

1. Select **Memory off** on INC-101. Run the diagnosis. Retries jumped from 3 to 20, connections reached 98% and the suspected cause has medium confidence.
2. Switch to **Memory on** and rerun. Both columns suspect retry amplification. Only the memory column warns about the failed pool increase. Point to the documents for INC-017 and INC-024.
3. Run INC-023 with memory on. Lock waits after a migration lead to a different diagnosis. The failed-pool warning disappears.
4. Return to INC-101. Open **Deployment checks** and evaluate `deploy-search-015`. It passes with no active rules. Close the dialog.
5. Choose **Record resolution**. Review the example rollback and recovery metrics. Propose the retry-budget rule above five attempts and save. The proposal is inactive.
6. **Run backtest**. Checkout and search would block, the safe checkout would pass. Enter a demo reviewer name, approve the rule and evaluate search again. The block cites INC-101. Verify that `deploy-safe-001` passes. These checks never execute deployments.
7. Close the dialog. Inspect the retained document ID and run INC-017. The saved rollback now appears for review because the two fixtures share a deployment change. This demonstrates matching across related fixtures in reverse historical order.
8. Select INC-101 again to show the saved learning curve. Part A replayed a separate six-scenario offline suite at eleven history sizes. The simulation passed four initially, five after the first seed and six after learning INC-103. This small scripted result cannot measure live model accuracy.

## If something goes wrong

| Symptom | Recovery |
|---|---|
| The incident list fails | Check the backend terminal and both origins. Restart the intended server, then use **Retry incidents**. Avoid resetting an unfamiliar database. |
| The chart is unavailable | The rest of the demo can run independently. Check the [saved report](../Part-A/eval/results/offline_evaluation.json) with `python -m scripts.evaluate --check` from the Part A environment in `Part-A/backend`. Restore the correct report before choosing **Retry chart**. |
| Memory fails or the comparison is incomplete | Use **Retry diagnosis** or select **Memory off** for current evidence. A partial comparison is hidden. Never present missing history as successful recall. |
| Saving times out | Refresh the timeline first. For an existing pending or failed record choose **Retry retention**. For an unsent draft retry unchanged so the same request key is reused. |
| The rule is missing or the result differs | Reopen **Review rule** on the retained INC-101 resolution. Check the threshold, preview, reviewer and active status. Other active rules can change the outcome. Restart with a fresh database if needed. |
| Local services cannot recover in time | Play the backup. It uses simulated memory and diagnosis. The [archived provider findings](hindsight-findings.md) describe a separate experiment. No live reset or provider calls are needed. |
