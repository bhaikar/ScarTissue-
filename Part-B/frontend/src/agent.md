# Part B · Browser source

## Purpose

`main.tsx` mounts the workspace. `App.tsx` owns the selected incident, comparison results, learning status, approval and deployment actions. `api.ts` wraps JSON requests. `styles.css` controls the responsive evidence panels.

Keep current evidence separate from history. Preserve failed-fix warnings and the distinction between proposed and active rules. Display decisions returned by the API. Avoid claiming that simulated retention changed a later diagnosis. Check [the API contract](../../../docs/PROJECT_GUIDE.md#http-api) before editing request or response types.

## Verification

Follow the [INC-101 walkthrough](../../../docs/PROJECT_GUIDE.md#follow-inc-101) on a fresh local demo. Check loading and error states, compare on and off, switch incidents, verify that approval changes the risky outcome, and check the safe control. Inspect narrow and wide layouts.

## Current checkpoint

Phase 1.2 reconciled this directory with the authored files on `origin/main`. Keep Part B independent of the Part A Python path.

Memory on sends two requests in sequence. The resolution form sends fixed retry data. Switching incidents can retain previous learning and deployment state. The client currently omits review details from blocked results.

Update this guide and all affected guides, then commit, push and verify the frontend checkpoint. Follow the [main procedure](../../../agent.md#every-checkpoint) and [frontend guide](../agent.md).
