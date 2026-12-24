# Part B · Demo data

## Purpose

`incidents.json` supplies six selectable incidents. `deployments.json` supplies two risky manifests and one safe control. Keep the data synthetic.

Part B reads a top-level incident array with structured logs, named metrics and typed deployments. Coordinate shared ID changes with Part A. The browser loads these manifests from GET /api/deployments so evaluation and backtest use identical inputs.

## Verification

Check `INC-101` for retry amplification, `INC-102` for thin evidence and `INC-023` and `INC-029` for competing explanations. Check all three deployments against the [example rule](../../../docs/PROJECT_GUIDE.md#prevention).

## Current checkpoint

Phase 4.2. Deployment checks now show rule previews, named reviewer actions and the three server fixtures. Browser checks passed at desktop and phone widths.

`deploy-search-015` demonstrates the cross-service case. The deployments endpoint and isolated backtest share this file. Keep deployment IDs unique.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
