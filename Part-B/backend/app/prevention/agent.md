# Part B · Deterministic evaluator

## Purpose

`schema.py` exports the rule types. `evaluator.py` reads allowlisted fields and evaluates `all` conditions for active rules.

Keep rule validation in sync with `contracts.py`. Reject arbitrary paths and generated expressions. Ordered comparisons exclude booleans. Invalid numeric comparisons must produce a review item and block the evaluation.

## Verification

From `Part-B/backend/`, run `python -m pytest -q tests/test_prevention.py`. Check attempts of 5 and 6, missing versus present budgets, inactive rules, unknown operators and type errors.

## Current checkpoint

Phase 1.2 reconciled this directory with the authored files on `origin/main`. Keep Part B independent of the Part A Python path.

The example rule matches retry attempts above five with a missing or null budget. A decision can also be blocked by `needs_review` without any violation.

Work on this part separately. Update this guide and every affected guide, then commit, push and verify each checkpoint. Follow the [main procedure](../../../../agent.md#every-checkpoint) and the [parent guide](../agent.md).
