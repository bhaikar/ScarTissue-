# Part B · Demo data

## Purpose

`incidents.json` supplies six selectable incidents. `deployments.json` supplies two risky manifests and one safe control. Keep the data synthetic.

Part B reads a top-level incident array with structured logs, named metrics and typed deployments. Coordinate shared ID changes with Part A. The browser also has inline deployment examples.

## Verification

Check `INC-101` for retry amplification, `INC-102` for thin evidence and `INC-023` and `INC-029` for competing explanations. Check all three deployments against the [example rule](../../../docs/PROJECT_GUIDE.md#prevention).

## Current checkpoint

Phase 1.2 reconciled this directory with the authored files on `origin/main`. Keep Part B independent of the Part A Python path.

`deploy-search-015` demonstrates the cross-service case. The current UI only constructs the checkout examples, and the backtest handler does not replay this file.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
