# Part B · Browser source

## Purpose

`main.tsx` mounts the workspace. `App.tsx` owns the selected incident, comparison results and deployment actions. `LearningPanel.tsx` owns the correction and resolution dialogs, history, retries and proposal approvals. `api.ts` wraps JSON requests. `styles.css` controls the responsive evidence panels.

Keep current evidence separate from history. Preserve failed-fix warnings and the distinction between proposed and active rules. Display decisions returned by the API. Distinguish local simulation from provider evidence. Check [the API contract](../../../docs/PROJECT_GUIDE.md#http-api) before editing request or response types.

## Verification

Follow the [INC-101 walkthrough](../../../docs/PROJECT_GUIDE.md#follow-inc-101) on a fresh local demo. Check loading and error states, compare on and off, switch incidents, verify that approval changes the risky outcome, and check the safe control. Inspect narrow and wide layouts.

## Current checkpoint

Phase 3.3. The browser supports corrections, verified outcomes, saved-record retries and proposal approval. The local workflow passed desktop and mobile browser checks. Live learning remains unverified.

Memory on sends two requests in sequence. Changing incidents remounts the learning panel. A draft keeps its key when an unchanged request is retried. Use Retry retention on failed or pending records and Check proposal after a reload. Test a narrow viewport and verify that switching incidents clears unrelated results.

Update this guide and all affected guides, then commit, push and verify the frontend checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and [frontend guide](../agent.md).
